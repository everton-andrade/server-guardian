#!/usr/bin/env python3
"""Full disposable-cloud-image lifecycle. Private keys/disks never enter reports."""
import argparse
import hashlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import urllib.error
from urllib.parse import unquote
import zipfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "tools"),
    str(ROOT / "sg-module00-controller-agent-v0.1"),
    str(ROOT / "lab"),
]
from manage import Lab
from sg00.identity import identity_create
from operator_flow import Workflow

IMAGES = [
    (
        "jammy",
        "https://cloud-images.ubuntu.com/minimal/releases/jammy/release/ubuntu-22.04-minimal-cloudimg-amd64.img",
        "SHA256SUMS",
        "sha256",
    ),
    (
        "noble",
        "https://cloud-images.ubuntu.com/minimal/releases/noble/release/ubuntu-24.04-minimal-cloudimg-amd64.img",
        "SHA256SUMS",
        "sha256",
    ),
    (
        "debian",
        "https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2",
        "SHA512SUMS",
        "sha512",
    ),
]


class AptProxy(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = self.path
        hosts = (
            "http://archive.ubuntu.com/",
            "http://security.ubuntu.com/",
            "http://deb.debian.org/",
            "http://security.debian.org/",
        )
        if not url.startswith(hosts):
            self.send_error(403)
            return
        try:
            r = urllib.request.urlopen(
                urllib.request.Request(
                    unquote(url.replace("http://", "https://", 1)),
                    headers={"User-Agent": "sg-reference-lab"},
                ),
                timeout=90,
            )
        except urllib.error.HTTPError as exc:
            r = exc
        except Exception:
            self.send_error(502)
            return
        self.send_response(r.status)
        for key in ("Content-Length", "Content-Type", "Last-Modified"):
            if r.headers.get(key):
                self.send_header(key, r.headers[key])
        self.end_headers()
        try:
            while chunk := r.read(262144):
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            r.close()

    def log_message(self, *args):
        pass


def create_output(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=False)


def completed(code):
    if not code:
        return False
    if code != "0":
        raise RuntimeError("Transient command failed: " + code)
    return True


def command(lab, vm, body, timeout=90):
    result = lab.ssh(vm, body, check=False, timeout=timeout)
    if result.returncode:
        raise RuntimeError(vm["name"] + ": " + result.stderr[-1500:])
    return result.stdout


def send(lab, vm, data, body):
    args = [
        "ssh",
        "-F",
        "/dev/null",
        "-p",
        str(vm["port"]),
        "-i",
        lab.config["ssh_key"],
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UserKnownHostsFile=" + lab.config["known_hosts"],
        vm["user"] + "@127.0.0.1",
        body,
    ]
    r = subprocess.run(args, input=data, capture_output=True, timeout=180)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-1000:])


def published_digest(text, filename, algorithm):
    """GNU and BSD manifests must name exactly the requested image and digest."""
    import re

    if algorithm not in {"sha256", "sha512"}:
        raise ValueError("Unsupported image digest algorithm")
    size = hashlib.new(algorithm).digest_size * 2
    entries = []
    for line in text.splitlines():
        bsd = re.fullmatch(r"([A-Z0-9]+) \((.+)\) = ([0-9a-fA-F]+)", line.strip())
        fields = line.split()
        if bsd and bsd[1] == algorithm.upper() and bsd[2] == filename:
            entries.append(bsd[3].lower())
        elif len(fields) == 2 and fields[1].lstrip("*").removeprefix("./") == filename:
            entries.append(fields[0].lower())
    if len(entries) != 1 or not re.fullmatch("[a-f0-9]{" + str(size) + "}", entries[0]):
        raise RuntimeError("No unique published image checksum")
    return entries[0]


def download(url, path, checksum_name, algorithm):
    text = (
        urllib.request.urlopen(url.rsplit("/", 1)[0] + "/" + checksum_name, timeout=60)
        .read()
        .decode()
    )
    filename = url.rsplit("/", 1)[-1]
    expected = published_digest(text, filename, algorithm)
    digest = hashlib.new(algorithm)
    with urllib.request.urlopen(url, timeout=120) as response, path.open(
        "wb"
    ) as target:
        while chunk := response.read(1024 * 1024):
            target.write(chunk)
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise RuntimeError("Image checksum mismatch")
    return dict(
        url=url,
        algorithm=algorithm,
        digest=expected,
        trust="HTTPS and published checksum; checksum signature not independently verified",
    )


def prepare_vm(
    base, root, name, url, checksum, algorithm, cached_image=None, port=32331, disk_directory=None
):
    root.mkdir(mode=0o700, parents=True)
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = base["library_path"]
    key = root / "transport"
    host = root / "host"
    for path in (key, host):
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(path)], check=True
        )
    disk = (Path(disk_directory) / (name + ".qcow2")) if disk_directory is not None else root / "disk.qcow2"
    image = root / "base.qcow2"
    if cached_image is None:
        provenance = download(url, image, checksum, algorithm)
    else:
        cache_path, provenance = cached_image
        actual = hashlib.new(provenance["algorithm"])
        with cache_path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                actual.update(chunk)
        if actual.hexdigest() != provenance["digest"]:
            raise RuntimeError("Cached official image changed")
        image.symlink_to(cache_path.resolve())
    subprocess.run(
        [
            base["qemu_img"],
            "create",
            "-f",
            "qcow2",
            "-F",
            "qcow2",
            "-b",
            str(image),
            str(disk),
            "12G",
        ],
        env=env,
        check=True,
        capture_output=True,
    )
    cloud = dict(
        users=[
            dict(
                name="tester",
                shell="/bin/bash",
                sudo=["ALL=(ALL) NOPASSWD:ALL"],
                ssh_authorized_keys=[key.with_suffix(".pub").read_text().strip()],
            )
        ],
        ssh_pwauth=False,
        disable_root=True,
        ssh_keys=dict(
            ed25519_private=host.read_text(),
            ed25519_public=host.with_suffix(".pub").read_text().strip(),
        ),
    )
    (root / "user-data").write_text("#cloud-config\n" + json.dumps(cloud))
    (root / "meta-data").write_text(
        "instance-id: sg-fresh-" + str(uuid4()) + "\nlocal-hostname: sg-" + name + "\n"
    )
    subprocess.run(
        [
            str(Path(base["qemu"]).parent / "genisoimage"),
            "-quiet",
            "-output",
            str(root / "seed.iso"),
            "-volid",
            "cidata",
            "-joliet",
            "-rock",
            str(root / "user-data"),
            str(root / "meta-data"),
        ],
        env=env,
        check=True,
        capture_output=True,
    )
    (root / "known_hosts").write_text(
        "[127.0.0.1]:" + str(port) + " " + host.with_suffix(".pub").read_text()
    )
    vm = dict(
        name=name,
        port=port,
        user="tester",
        image=str(disk),
        seed=str(root / "seed.iso"),
        group="fresh",
    )
    cfg = dict(base, ssh_key=str(key), known_hosts=str(root / "known_hosts"), vms=[vm])
    (root / "lab.json").write_text(json.dumps(cfg))
    return Lab(root / "lab.json"), vm, provenance


def make_upgrade(artifact):
    buffer = io.BytesIO()
    with zipfile.ZipFile(artifact) as src, zipfile.ZipFile(
        buffer, "w", zipfile.ZIP_DEFLATED
    ) as dest:
        data = {n: src.read(n) for n in src.namelist() if not n.endswith("/")}
        name = "server-guardian/sg-module00-controller-agent-v0.1/sg00/__init__.py"
        data[name] += b'\nACCEPTANCE_BUILD_MARKER = "B"\n'
        m = json.loads(data["server-guardian/release-manifest.json"])
        m["files"][name.removeprefix("server-guardian/")] = hashlib.sha256(
            data[name]
        ).hexdigest()
        data["server-guardian/release-manifest.json"] = json.dumps(m).encode()
        for name, content in data.items():
            dest.writestr(name, content)
    return buffer.getvalue()


def bootstrap_apt(lab, vm):
    ssh = [
        "ssh",
        "-F",
        "/dev/null",
        "-p",
        str(vm["port"]),
        "-i",
        lab.config["ssh_key"],
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UserKnownHostsFile=" + lab.config["known_hosts"],
    ]
    proxy = subprocess.Popen(
        ssh + ["-N", "-R", "127.0.0.1:18880:127.0.0.1:18880", "tester@127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    setup = """set -e
trap 'echo $? > /home/tester/setup.exit' EXIT
printf '%s\n' 'Acquire::http::Proxy "http://127.0.0.1:18880"; Acquire::GzipIndexes "true"; Acquire::Languages "none"; Dir::Cache::pkgcache ""; Dir::Cache::srcpkgcache "";' | sudo tee /etc/apt/apt.conf.d/99sg-test-proxy >/dev/null
sudo sed -i 's|https://|http://|g' /etc/apt/mirrors/*.list /etc/apt/sources.list.d/*.sources 2>/dev/null || true
sudo find /var/lib/apt/lists -maxdepth 1 -type f -name "*Packages" -delete
sudo apt-get update -qq --error-on=any
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-venv python3-cryptography
"""
    send(lab, vm, setup.encode(), "cat > /home/tester/setup.sh")
    command(
        lab,
        vm,
        "rm -f /home/tester/setup.exit; sudo systemd-run --collect --unit=sg-fresh-setup /bin/bash /home/tester/setup.sh",
    )
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        result = command(
            lab, vm, "cat /home/tester/setup.exit 2>/dev/null || true"
        ).strip()
        if completed(result):
            command(
                lab,
                vm,
                "set -e; python3 -m venv /home/tester/preflight-venv; python3 -c 'import cryptography'",
                timeout=180,
            )
            break
        time.sleep(3)
    else:
        raise RuntimeError("Setup deadline exceeded")
    proxy.terminate()
    proxy.wait(timeout=10)


def provision_machine(
    args,
    base,
    name,
    url,
    checksum,
    algorithm,
    cached_image=None,
    port=32331,
    controller_state=None,
    system_bootstrap=None,
    memory_mb=640,
    disk_directory=None,
):
    private = args.output / "private" / name
    public = args.output / "reports" / name
    public.mkdir(parents=True, exist_ok=True)
    lab, vm, provenance = prepare_vm(
        base, private, name, url, checksum, algorithm, cached_image, port, disk_directory
    )
    vm["memory_mb"] = memory_mb
    lab.config["vms"][0]["memory_mb"] = memory_mb
    (private / "lab.json").write_text(json.dumps(lab.config))
    journal = []

    def event(stage, **data):
        journal.append(dict(stage=stage, **data))
        (public / "events.json").write_text(json.dumps(journal, indent=2))
        print(name, stage, flush=True)

    event("image_verified", **provenance)
    lab.up(vm)
    event(
        "first_ssh",
        trust="Host public key generated into private NoCloud seed before first connection; StrictHostKeyChecking=yes",
    )
    (system_bootstrap or bootstrap_apt)(lab, vm)
    event(
        "system_dependencies_installed",
        os=command(lab, vm, "cat /etc/os-release").strip(),
    )
    wheels = io.BytesIO()
    with tarfile.open(fileobj=wheels, mode="w:gz") as tar:
        for p in args.wheelhouse.glob("*.whl"):
            if p.name.startswith(
                (
                    "cryptography",
                    "cffi",
                    "pycparser",
                    "pydantic",
                    "annotated_types",
                    "typing_",
                    "setuptools",
                    "wheel-",
                )
            ):
                tar.add(p, arcname="wheels/" + p.name)
    send(lab, vm, wheels.getvalue(), "tar xzf - -C /home/tester")
    send(lab, vm, args.artifact.read_bytes(), "cat > /home/tester/release-a.zip")
    send(lab, vm, make_upgrade(args.artifact), "cat > /home/tester/release-b.zip")
    command(
        lab,
        vm,
        "python3 -m zipfile -e release-a.zip source-a; python3 -m zipfile -e release-b.zip source-b",
    )

    def install(which):
        body = f"PIP_NO_INDEX=1 PIP_FIND_LINKS=/home/tester/wheels python3 /home/tester/source-{which}/server-guardian/guardian-install.py --prefix /home/tester/guardian install --source /home/tester/source-{which}/server-guardian --role agent --wheelhouse /home/tester/wheels"
        body = (
            "set -e\ntrap 'echo $? > /home/tester/install-"
            + which
            + ".exit' EXIT\n"
            + body
        )
        send(lab, vm, body.encode(), f"cat > /home/tester/install-{which}.sh")
        command(
            lab,
            vm,
            f"rm -f /home/tester/install-{which}.exit; sudo systemd-run --collect --uid=tester --unit=sg-install-{which} /bin/bash /home/tester/install-{which}.sh",
        )
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            exitcode = command(
                lab, vm, f"cat /home/tester/install-{which}.exit 2>/dev/null || true"
            ).strip()
            done = completed(exitcode)
            r = lab.ssh(
                vm,
                'test -f /home/tester/guardian/active.json && test ! -e /home/tester/guardian/pending.json && test "$(readlink /home/tester/guardian/current)" != "$(cat /home/tester/old-link 2>/dev/null)"',
                check=False,
            )
            if done and r.returncode == 0:
                return
            time.sleep(3)
        raise RuntimeError("Installation deadline; inspect private journal")

    install("a")
    event("fresh_agent_installed")
    controller = (
        private / "controller" if controller_state is None else Path(controller_state)
    )
    if controller_state is None:
        identity_create(controller, "controller")
    elif not (controller / "private.key").is_file():
        raise ValueError("Missing shared controller identity")
    send(
        lab,
        vm,
        (controller / "identity.json").read_bytes(),
        "cat > /home/tester/controller.json",
    )
    command(
        lab,
        vm,
        "guardian/current/venv/bin/python -m sg00.provision agent-init --state /home/tester/agent-state --controller-public /home/tester/controller.json",
    )
    agent_public = json.loads(
        command(lab, vm, "cat /home/tester/agent-state/identity.json")
    )
    (private / "agent.json").write_text(json.dumps(agent_public))
    send(
        lab,
        vm,
        b"#!/bin/sh\nexec /home/tester/guardian/current/venv/bin/python -m sg00.agent --state /home/tester/agent-state\n",
        "cat > /home/tester/agent-entry; chmod 700 /home/tester/agent-entry",
    )
    agentkey = private / "agent-ssh"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(agentkey)], check=True
    )
    line = (
        'restrict,command="/home/tester/agent-entry" '
        + agentkey.with_suffix(".pub").read_text()
    )
    send(lab, vm, line.encode(), "cat >> /home/tester/.ssh/authorized_keys")
    auditconf = private / "audit.conf"
    adminconf = private / "admin.conf"
    for file, key in [(auditconf, agentkey), (adminconf, Path(lab.config["ssh_key"]))]:
        file.write_text(
            f'Host default\n HostName 127.0.0.1\n User tester\n Port {vm["port"]}\n IdentityFile {key}\n'
        )
    command(
        lab,
        vm,
        "sudo bash /home/tester/source-a/server-guardian/hardening/install.sh",
        timeout=120,
    )
    pin = json.loads(
        command(
            lab,
            vm,
            "sudo /opt/server-guardian-hardlinks/sg-controls enroll /home/tester/controller.json",
        )
    )
    (private / "pin.json").write_text(json.dumps(pin))
    registry = dict(
        schema_version=1,
        targets=[
            dict(
                name=name,
                server_id=agent_public["id"],
                ssh_config=str(auditconf),
                known_hosts=lab.config["known_hosts"],
                controller_state=str(controller),
                agent_public=str(private / "agent.json"),
            )
        ],
    )
    (private / "targets.json").write_text(json.dumps(registry))
    group = dict(
        name="fresh-" + name,
        registry=str(private / "targets.json"),
        checks=[dict(name="DNS localhost", type="dns", target="localhost")],
        hardening={
            name: dict(
                broker_pin=str(private / "pin.json"),
                controller_state=str(controller),
                ssh_config=str(adminconf),
                known_hosts=lab.config["known_hosts"],
            )
        },
    )
    (private / "group.json").write_text(json.dumps(group))
    flow = Workflow(private / "operation")
    flow.initialize(private / "group.json")
    flow.audit()
    event(
        "first_signed_ssh_audit",
        agent_id=agent_public["id"],
        broker_id=pin["server_id"],
    )
    return dict(
        lab=lab,
        vm=vm,
        provenance=provenance,
        private=private,
        public=public,
        controller=controller,
        flow=flow,
        event=event,
        install=install,
    )


def run_machine(args, base, name, url, checksum, algorithm):
    context = provision_machine(args, base, name, url, checksum, algorithm)
    lab, vm = context["lab"], context["vm"]
    private, public = context["private"], context["public"]
    flow, event, install = context["flow"], context["event"], context["install"]
    native = int(command(lab, vm, "sudo cat /proc/sys/kernel/kptr_restrict"))
    if native == 2:
        raise RuntimeError("Image already hardened; explicit baseline fixture required")
    plan = flow.plan("SG-03-KPTR")
    batch = flow.apply(plan["plan_hash"])
    assert batch["status"] == "pending_reboot"
    event("hardening_applied", batch=plan["id"], initial=native)
    before = command(lab, vm, "cat /proc/sys/kernel/random/boot_id").strip()
    lab.down(vm)
    lab.up(vm)
    assert command(lab, vm, "cat /proc/sys/kernel/random/boot_id").strip() != before
    batch = flow.verify()
    assert batch["status"] == "completed"
    flow.audit()
    event("apply_reboot_verified")
    batch = flow.recover(True)
    assert batch["steps"][0]["status"] == "pending_recovery_reboot"
    event("recovery_requires_reboot", status=batch["steps"][0]["status"])
    assert batch["steps"][0]["status"] not in (
        "manual_intervention",
        "service_failed_no_change",
    )
    lab.down(vm)
    lab.up(vm)
    batch = flow.verify()
    assert batch["steps"][0]["status"] == "restored"
    assert int(command(lab, vm, "sudo cat /proc/sys/kernel/kptr_restrict")) == native
    flow.audit()
    event("rollback_reboot_verified")
    fingerprint = "find /home/tester/agent-state -type f -exec sha256sum {} + | sort"
    hashes = command(lab, vm, fingerprint)
    command(lab, vm, "readlink /home/tester/guardian/current > /home/tester/old-link")
    install("b")
    assert command(lab, vm, fingerprint) == hashes
    flow.audit()
    event(
        "agent_update_verified",
        state_preserved=True,
        upgrade="controlled Python marker; unchanged state schema",
    )
    command(
        lab,
        vm,
        "python3 /home/tester/source-b/server-guardian/guardian-install.py --prefix /home/tester/guardian rollback",
    )
    flow.audit()
    event("agent_code_rollback_verified")
    flow.report()
    shutil.copy2(flow.root / "result.json", public / "result.json")
    shutil.copy2(flow.root / "result.html", public / "result.html")
    batch = flow.batch()
    (public / "batch.json").write_text(json.dumps(batch, indent=2))
    shutil.copy2(flow.root / "recovery.json", public / "recovery.json")
    event("passed", reboots=2)
    lab.down(vm)
    # Retain private trust records and public evidence; disks are disposable for capacity.
    for file in ["disk.qcow2", "base.qcow2"]:
        (private / file).unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--wheelhouse", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--base-manifest", type=Path, required=True)
    args = p.parse_args()
    args.output = args.output.resolve()
    create_output(args.output)
    base = json.loads(args.base_manifest.read_text())
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 18880), AptProxy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for item in IMAGES:
            if shutil.disk_usage(args.output).free < 850 * 1024 * 1024:
                raise RuntimeError("Insufficient host space for next pristine image")
            run_machine(args, base, *item)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
