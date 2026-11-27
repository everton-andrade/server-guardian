"""Repeatable Rocky lab matrix; reuses signed executors and clean checkpoints.

Requires local QEMU configuration and an offline wheelhouse. No production
firewall/DNS/profile is enabled by this runner. Private VM state stays separate
from reports and must never be committed.
"""

import argparse
import http.server
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
import threading
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lab"), str(ROOT / "tools"),
               str(ROOT / "sg-module00-controller-agent-v0.1")]
from fresh_install_acceptance import command, download, provision_machine, send
from isolated_controls import Matrix, assert_disk_baseline, sha, verify_cache
from isolation_scenarios import combined, faults, groups
from manage import Lab
from operator_flow import Workflow
from control_catalog import Catalog
from sg00.identity import identity_create

IMAGE_NAME = "Rocky-10-GenericCloud-Base-10.3-20261112.0.x86_64.qcow2"
IMAGE_URL = "https://download.rockylinux.org/pub/rocky/10/images/x86_64/" + IMAGE_NAME
IMAGE_SHA256 = "68eae06d402c8b19e7dca06e85bdc43a3476089afa3ee20d93d0d43cf9871e9e"


class OfficialRepositories(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        parts = path.lstrip("/").split("/", 1)
        repositories = {"baseos": "BaseOS", "appstream": "AppStream"}
        if (len(parts) != 2 or parts[0] not in repositories
                or ".." in parts[1].split("/") or "\\" in path or "\x00" in path):
            self.send_error(403)
            return
        url = ("https://download.rockylinux.org/pub/rocky/10/" + repositories[parts[0]]
               + "/x86_64/os/" + urllib.parse.quote(parts[1], safe="/.-_+"))
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                self.send_response(200)
                if response.headers.get("Content-Length"):
                    self.send_header("Content-Length", response.headers["Content-Length"])
                self.end_headers()
                shutil.copyfileobj(response, self.wfile)
        except OSError:
            self.close_connection = True

    def log_message(self, *args):
        pass


class RockyMatrix(Matrix):
    def __init__(self, args):
        self.args = args
        self.base = json.loads(args.base_manifest.read_text())
        self.root = args.output.resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=args.resume)
        self.rows, self.nodes, self.tunnels = [], {}, []
        self.controller = self.root / "controller"
        if not self.controller.exists():
            identity_create(self.controller, "controller")
        self.artifact_digest = sha(args.artifact)
        previous = None
        if args.resume and (self.root / "summary.json").exists():
            previous = json.loads((self.root / "summary.json").read_text())
            if previous["artifact_sha256"] != self.artifact_digest:
                raise ValueError("Resume requires the same candidate artifact")
            self.rows = previous["scenarios"]
        self.wheel_digests = {p.name: sha(p) for p in args.wheelhouse.glob("*.whl")}
        if previous is not None and previous["wheel_sha256"] != self.wheel_digests:
            raise ValueError("Resume requires the same offline wheelhouse")
        self.url = ("rocky", IMAGE_URL, IMAGE_NAME + ".CHECKSUM", "sha256")
        self.distribution = ("rocky-10.3.qcow2", "Rocky Linux 10.3 x86_64/x86-64-v3")
        args.image_cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.image = args.image_cache / self.distribution[0]
        metadata = args.image_cache / "provenance.json"
        if self.image.exists():
            self.provenance = json.loads(metadata.read_text())
        else:
            self.provenance = download(IMAGE_URL, self.image, self.url[2], "sha256")
            metadata.write_text(json.dumps(self.provenance, indent=2))
        if self.provenance["digest"] != IMAGE_SHA256:
            raise ValueError("Image differs from the reviewed official Rocky 10.3 image")
        verify_cache(self.image, self.provenance)
        self.image.chmod(0o400)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 18880), OfficialRepositories)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def bootstrap(self, lab, vm):
        assert command(lab, vm, "getenforce").strip() == "Enforcing"
        assert command(lab, vm, "update-crypto-policies --show").strip() == "DEFAULT"
        key = "/etc/pki/rpm-gpg/RPM-GPG-KEY-Rocky-10"
        script = ("sudo dnf -y --disablerepo='*' "
                  "--repofrompath=sg-baseos,http://10.0.2.2:18880/baseos/ "
                  "--repofrompath=sg-appstream,http://10.0.2.2:18880/appstream/ "
                  "--setopt=sg-baseos.gpgcheck=1 --setopt=sg-appstream.gpgcheck=1 "
                  "--setopt=sg-baseos.gpgkey=file://" + key + " "
                  "--setopt=sg-appstream.gpgkey=file://" + key + " "
                  "install python3-pip python3-cryptography postgresql-server postgresql curl")
        output = command(lab, vm, script, timeout=1200)
        (lab.root / "rpm-install.log").write_text(output)

    def provision(self, case, name=None, port=32331, controller_state=None):
        key = "b" if case in {"groups-peer", "pair-peer"} else "a"
        actual_name = "rocky-" + key
        if key not in self.nodes:
            node_root = self.root / "nodes" / key
            private = node_root / "private" / actual_name
            if (private / "pin.json").exists():
                lab = Lab(private / "lab.json")
                c = dict(lab=lab, vm=lab.config["vms"][0], private=private,
                         controller=self.controller, flow=Workflow(private / "operation"))
            else:
                if private.exists():
                    partial = Lab(private / "lab.json")
                    partial.down(partial.config["vms"][0])
                    shutil.rmtree(private)
                if shutil.disk_usage(self.root).free < 650 * 1024 * 1024:
                    raise RuntimeError("Insufficient free space for another temporary Rocky node")
                try:
                    c = provision_machine(
                        argparse.Namespace(output=node_root, artifact=self.args.artifact,
                                           wheelhouse=self.args.wheelhouse),
                        self.base, actual_name, *self.url[1:], cached_image=(self.image, self.provenance),
                        port=32331 if key == "a" else 32332,
                        controller_state=self.controller, system_bootstrap=self.bootstrap, memory_mb=1536,
                    )
                except Exception:
                    if (private / "lab.json").exists():
                        partial = Lab(private / "lab.json")
                        partial.down(partial.config["vms"][0])
                    raise
            c["prepared"] = (node_root / "prepared.json").exists()
            if c["prepared"] and json.loads((node_root / "prepared.json").read_text())["artifact_sha256"] != self.artifact_digest:
                raise ValueError("Prepared checkpoint belongs to another candidate")
            self.nodes[key] = c
        c = self.nodes[key]
        verify_cache(self.image, self.provenance)
        if sha(self.args.artifact) != self.artifact_digest:
            raise ValueError("Candidate artifact changed during qualification")
        if {p.name: sha(p) for p in self.args.wheelhouse.glob("*.whl")} != self.wheel_digests:
            raise ValueError("Offline wheelhouse changed during qualification")
        if c.get("tunnel"):
            c["tunnel"][0].terminate()
            c["tunnel"][0].wait(timeout=10)
            c.pop("tunnel")
        if c["prepared"]:
            c["lab"].down(c["vm"])
            c["lab"].checkpoint(c["vm"], "restore", "rocky-clean-prepared")
        c["lab"].up(c["vm"])
        assert_disk_baseline(c["lab"], c["vm"])
        c["case"] = case
        c["public"] = self.root / "cases" / case / "reports" / actual_name
        c["public"].mkdir(parents=True, exist_ok=True)
        c["api_case"] = None
        for source, destination in [("pin.json", "broker-pin.json"), ("agent.json", "agent-public.json")]:
            shutil.copyfile(c["private"] / source, c["public"] / destination)
        shutil.copyfile(self.controller / "identity.json", c["public"] / "controller-public.json")
        c["lab"].config.update(controller=str(self.controller),
                                 audit_controller=str(c["private"] / "controller"))
        c["vm"]["broker_pin"] = str(c["private"] / "pin.json")
        shutil.copyfile(c["private"] / "admin.conf", c["private"] / (actual_name + ".conf"))
        return c

    def install_api(self, c):
        if not c["prepared"]:
            wheels = io.BytesIO()
            with tarfile.open(fileobj=wheels, mode="w:gz") as archive:
                for path in self.args.wheelhouse.glob("*.whl"):
                    archive.add(path, arcname="wheels/" + path.name)
            send(c["lab"], c["vm"], wheels.getvalue(), "tar xzf - -C /home/tester")
            output = command(c["lab"], c["vm"],
                             "sudo env PIP_NO_INDEX=1 PIP_FIND_LINKS=/home/tester/wheels "
                             "bash /home/tester/source-a/server-guardian/lab/reference_api/install.sh "
                             "--lab --skip-packages", timeout=1200)
            (c["private"] / "reference-install.log").write_text(output)
            command(c["lab"], c["vm"], "sudo install -d -o sg_reference -g sg_reference /var/lib/sg-reference/isolated")
            self.ready(c)
            c["lab"].down(c["vm"])
            c["lab"].checkpoint(c["vm"], "snapshot", "rocky-clean-prepared")
            marker = self.root / "nodes" / c["vm"]["name"].removeprefix("rocky-") / "prepared.json"
            marker.write_text(json.dumps(dict(artifact_sha256=self.artifact_digest,
                                              baseline="Installed dependencies/API, no applied hardening; private identities retained")))
            c["prepared"] = True
            c["lab"].up(c["vm"])
        if c["api_case"] != c["case"]:
            self.api(c, "baseline", baseline=True)
            c["api_case"] = c["case"]

    def observe(self, c, label):
        assert command(c["lab"], c["vm"], "getenforce").strip() == "Enforcing"
        assert command(c["lab"], c["vm"], "update-crypto-policies --show").strip() == "DEFAULT"
        native = dict(stage=label, selinux="Enforcing", crypto_policy="DEFAULT",
                      boot_id=command(c["lab"], c["vm"], "cat /proc/sys/kernel/random/boot_id").strip())
        (c["public"] / (label + "-native.json")).write_text(json.dumps(native, indent=2))
        super().observe(c, label)
        shutil.copyfile(c["flow"].root / "audit.json", c["public"] / (label + "-audit.json"))

    def independent(self, control):
        super().independent(control)
        self.rows[-1]["scenario"] = "clean_prepared_checkpoint_independent"
        self.rows[-1]["limits"] = "Same VM restored to a clean prepared disk checkpoint; identities are not regenerated per case"
        self.save()

    def dispose(self, c):
        if c.get("tunnel"):
            c["tunnel"][0].terminate()
            c["tunnel"][0].wait(timeout=10)
            c.pop("tunnel")
        c["lab"].down(c["vm"])

    def close(self):
        for c in self.nodes.values():
            self.dispose(c)
        for process in self.tunnels:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
        self.server.shutdown()
        self.server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true")
    for name in ["base-manifest", "artifact", "wheelhouse", "image-cache", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--scenario", choices=["individual", "combined", "faults", "groups", "pair", "password"], required=True)
    args = parser.parse_args()
    if not args.lab:
        parser.error("Disposable QEMU lab only; --lab required")
    matrix = RockyMatrix(args)
    try:
        if args.scenario == "individual":
            passed = {row.get("control") for row in matrix.rows if row.get("scenario") == "clean_prepared_checkpoint_independent" and row.get("status") == "passed"}
            for control in Catalog().controls:
                if control.id not in passed:
                    matrix.independent(control)
        elif args.scenario in {"pair", "password"}:
            from rocky_cross_vm import pair, password
            {"pair": pair, "password": password}[args.scenario](matrix)
        else:
            {"combined": combined, "faults": faults, "groups": groups}[args.scenario](matrix)
    finally:
        matrix.save()
        matrix.close()


if __name__ == "__main__":
    main()
