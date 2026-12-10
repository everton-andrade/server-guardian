#!/usr/bin/env python3
"""Fresh Ubuntu/Debian per scenario. Official base, new keys, real SSH/API/SQL.

Only maintained integrated controls run here. Experimental report profiles are
inventoried separately and never become broker payloads through this harness.
"""
import argparse
import hashlib
import http.server
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
import threading
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT),
    str(ROOT / "tools"),
    str(ROOT / "lab"),
    str(ROOT / "sg-module00-controller-agent-v0.1"),
]
from fresh_install_acceptance import (
    AptProxy,
    IMAGES,
    command,
    download,
    provision_machine,
    send,
)
from control_catalog import Catalog
from persistence_acceptance import verify_machine


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while data := f.read(1024 * 1024):
            h.update(data)
    return h.hexdigest()


def verify_cache(path, provenance):
    algorithm = provenance["algorithm"]
    if algorithm not in {"sha256", "sha512"}:
        raise ValueError("Unsupported image digest algorithm")
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        while data := stream.read(1024 * 1024):
            digest.update(data)
    if digest.hexdigest() != provenance["digest"]:
        raise ValueError("Immutable base checksum mismatch")


def assert_disk_baseline(lab, vm):
    output = command(
        lab,
        vm,
        "sudo find /etc/sysctl.d -maxdepth 1 -name 'zzzz-server-guardian-*' -print",
    )
    if output.strip():
        raise ValueError("Scenario inherited an installed hardening policy")


class Matrix:
    def __init__(self, args):
        self.args = args
        self.base = json.loads(args.base_manifest.read_text())
        self.root = args.output.resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.rows = []
        self.artifact_digest = sha(args.artifact)
        self.wheel_digests = {p.name: sha(p) for p in args.wheelhouse.glob("*.whl")}
        self.url = next(i for i in IMAGES if i[0] == getattr(args, "distribution", "noble"))
        self.distribution = {
            "noble": ("ubuntu-24.04.qcow2", "Ubuntu Server 24.04 amd64"),
            "jammy": ("ubuntu-22.04.qcow2", "Ubuntu Server 22.04 amd64"),
            "debian": ("debian-13.qcow2", "Debian 13 amd64"),
        }[self.url[0]]
        args.image_cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.image = args.image_cache / self.distribution[0]
        provenance = args.image_cache / "provenance.json"
        if self.image.exists():
            self.provenance = json.loads(provenance.read_text())
            verify_cache(self.image, self.provenance)
        else:
            self.provenance = download(
                *[self.url[1], self.image, self.url[2], self.url[3]]
            )
            provenance.write_text(json.dumps(self.provenance, indent=2))
        self.image.chmod(0o400)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 18880), AptProxy)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.tunnels = []

    def save(self):
        (self.root / "summary.json").write_text(
            json.dumps(
                dict(
                    schema_version=1,
                    distribution=dict(name=self.url[0], platform=self.distribution[1]),
                    image=self.provenance,
                    artifact_sha256=self.artifact_digest,
                    wheel_sha256=self.wheel_digests,
                    scenarios=self.rows,
                ),
                indent=2,
            )
        )

    def provision(self, case, name=None, port=32331, controller_state=None):
        verify_cache(self.image, self.provenance)
        if sha(self.args.artifact) != self.artifact_digest:
            raise RuntimeError("Candidate artifact changed during qualification")
        if {
            p.name: sha(p) for p in self.args.wheelhouse.glob("*.whl")
        } != self.wheel_digests:
            raise RuntimeError("Offline wheelhouse changed during qualification")
        if shutil.disk_usage(self.root).free < 1100 * 1024 * 1024:
            raise RuntimeError("Insufficient host capacity for fresh scenario")
        case_root = self.root / "cases" / case
        args = SimpleNamespace(
            output=case_root,
            artifact=self.args.artifact,
            wheelhouse=self.args.wheelhouse,
        )
        context = provision_machine(
            args,
            self.base,
            name or self.url[0],
            *self.url[1:],
            cached_image=(self.image, self.provenance),
            port=port,
            controller_state=controller_state,
        )
        assert_disk_baseline(context["lab"], context["vm"])
        return context

    def install_api(self, c):
        lab, vm = c["lab"], c["vm"]
        wheels = io.BytesIO()
        with tarfile.open(fileobj=wheels, mode="w:gz") as tar:
            for p in self.args.wheelhouse.glob("*.whl"):
                tar.add(p, arcname="wheels/" + p.name)
        send(lab, vm, wheels.getvalue(), "tar xzf - -C /home/tester")
        script = """set -e
trap 'echo $? > /home/tester/api-install.exit' EXIT
printf '%s\\n' 'Acquire::http::Proxy "http://10.0.2.2:18880"; Acquire::GzipIndexes "true"; Acquire::Languages "none"; Dir::Cache::pkgcache ""; Dir::Cache::srcpkgcache "";' > /etc/apt/apt.conf.d/99sg-test-proxy
export PIP_NO_INDEX=1 PIP_FIND_LINKS=/home/tester/wheels
bash /home/tester/source-a/server-guardian/lab/reference_api/install.sh --lab
install -d -o sg_reference -g sg_reference /var/lib/sg-reference/isolated
"""
        send(lab, vm, script.encode(), "cat > /home/tester/api-install.sh")
        command(
            lab,
            vm,
            "rm -f /home/tester/api-install.exit; sudo systemd-run --collect --unit=sg-isolated-api /bin/bash /home/tester/api-install.sh",
        )
        deadline = time.monotonic() + 1200
        while time.monotonic() < deadline:
            code = command(
                lab, vm, "cat /home/tester/api-install.exit 2>/dev/null || true"
            ).strip()
            if code:
                if code != "0":
                    raise RuntimeError("API installation failed: " + code)
                break
            time.sleep(3)
        else:
            raise RuntimeError("API install deadline")
        self.api(c, "baseline", baseline=True)
        dependencies = command(
            lab, vm, "dpkg-query -W -f='${binary:Package} ${Version}\\n' | sort"
        )
        (c["public"] / "packages.txt").write_text(dependencies)
        (c["public"] / "dependency-fingerprint.json").write_text(
            json.dumps(
                dict(
                    packages_sha256=hashlib.sha256(dependencies.encode()).hexdigest(),
                    reference_release=command(
                        lab, vm, "readlink /opt/server-guardian-reference/current"
                    ).strip(),
                ),
                indent=2,
            )
        )

    def ready(self, c):
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            result = c["lab"].ssh(
                c["vm"],
                "curl --fail --max-time 5 -s http://127.0.0.1:18765/health/ready",
                check=False,
                timeout=12,
            )
            if (
                result.returncode == 0
                and json.loads(result.stdout)["status"] == "ready"
            ):
                return
            time.sleep(2)
        raise RuntimeError("API readiness deadline")

    def api(self, c, label, baseline=False):
        self.ready(c)
        mode = "baseline" if baseline else "verify"
        script = (
            """sudo bash -c 'set -e; cd /opt/server-guardian-reference/current; set -a; source /etc/sg-reference/environment; set +a; runuser -u sg_reference --preserve-environment -- venv/bin/python -m lab.reference_api.acceptance """
            + mode
            + " --credentials /var/lib/sg-reference/credentials.json --state /var/lib/sg-reference/isolated/state.json --output /var/lib/sg-reference/isolated/"
            + label
            + "'"
        )
        command(c["lab"], c["vm"], script, timeout=300)
        report = json.loads(
            command(
                c["lab"],
                c["vm"],
                "sudo cat /var/lib/sg-reference/isolated/" + label + "/report.json",
            )
        )
        assert report["status"] == "passed" and len(report["checks"]) == 7
        folder = c["public"] / "api"
        folder.mkdir(exist_ok=True)
        (folder / (label + ".json")).write_text(json.dumps(report, indent=2))
        print(c["vm"]["name"], "API", label, "7 passed", flush=True)

    def observe(self, c, label):
        self.api(c, label)
        c["flow"].audit()

    def independent(self, control):
        c = self.provision(control.id)
        try:
            self.install_api(c)
            original = {
                x.parameter: int(
                    command(c["lab"], c["vm"], "sudo sysctl -n " + x.parameter)
                )
                for x in Catalog().controls
            }

            def observer(label):
                self.observe(c, label)
                for other in Catalog().controls:
                    if other.id != control.id:
                        actual = int(
                            command(
                                c["lab"], c["vm"], "sudo sysctl -n " + other.parameter
                            )
                        )
                        assert actual == original[other.parameter], (
                            other.id + " changed during isolated control"
                        )

            # Reuse the reviewed signed broker / durable recovery acceptance.
            manifest = c["lab"].config
            manifest.update(
                controller=str(c["controller"]),
                audit_controller=str(c["private"] / "controller"),
            )
            c["vm"]["broker_pin"] = str(c["private"] / "pin.json")
            shutil.copy2(
                c["private"] / "admin.conf", c["private"] / (c["vm"]["name"] + ".conf")
            )
            output = c["public"] / "persistence"
            output.mkdir()
            verify_machine(c["lab"], c["vm"], [control], output, observer=observer)
            c["lab"].down(c["vm"])
            c["lab"].up(c["vm"])
            self.observe(c, "native_after_fixture_removal")
            for key, value in original.items():
                assert int(command(c["lab"], c["vm"], "sudo sysctl -n " + key)) == value
            assert_disk_baseline(c["lab"], c["vm"])
            self.rows.append(
                dict(
                    control=control.id,
                    status="passed",
                    scenario="fresh_independent",
                    image_digest=self.provenance["digest"],
                    image_digest_algorithm=self.provenance["algorithm"],
                    **({"image_sha256": self.provenance["digest"]} if self.provenance["algorithm"] == "sha256" else {}),
                    native_values=original,
                    fixture="Explicit adversarial sysctl assignment for this control only; removed before third reboot",
                    reboots=3,
                    other_controls_unchanged=True,
                    reports=str(c["public"].relative_to(self.root)),
                )
            )
            self.save()
        finally:
            self.dispose(c)

    def dispose(self, c):
        if c.get("tunnel"):
            c["tunnel"][0].terminate()
            c["tunnel"][0].wait(timeout=10)
        c["lab"].down(c["vm"])
        for name in ["disk.qcow2", "base.qcow2"]:
            (c["private"] / name).unlink(missing_ok=True)
        verify_cache(self.image, self.provenance)

    def close(self):
        for p in self.tunnels:
            p.terminate()
            p.wait(timeout=10)
        self.server.shutdown()
        self.server.server_close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--wheelhouse", type=Path, required=True)
    p.add_argument("--base-manifest", type=Path, required=True)
    p.add_argument("--image-cache", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--distribution", choices=[item[0] for item in IMAGES], default="noble")
    p.add_argument("--control", action="append")
    p.add_argument(
        "--scenario",
        choices=["individual", "faults", "combined", "groups", "all"],
        default="individual",
    )
    args = p.parse_args()
    matrix = Matrix(args)
    try:
        controls = (
            [Catalog().lookup(x) for x in args.control]
            if args.control
            else Catalog().controls
        )
        if args.scenario in ("individual", "all"):
            for c in controls:
                matrix.independent(c)
            if args.scenario == "all":
                from isolation_scenarios import run_scenario

                for scenario in ("faults", "combined", "groups"):
                    run_scenario(matrix, scenario)
        else:
            from isolation_scenarios import run_scenario

            run_scenario(matrix, args.scenario)
    finally:
        matrix.close()


if __name__ == "__main__":
    main()
