import sys, json, subprocess, hashlib, tarfile, io, time, argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manage import Lab

p = argparse.ArgumentParser(
    description="Offline integration acceptance on an overlay of an advanced stopped VM; no USG audit/fix"
)
p.add_argument("--manifest", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
p.add_argument("--vm", required=True)
args = p.parse_args()
repo = Path(__file__).resolve().parents[1]
root = args.output.resolve()
root.mkdir(mode=0o700, exist_ok=False)
original = Lab(args.manifest.resolve())
vm = next(v for v in original.config["vms"] if v["name"] == args.vm)
assert not original.process(vm)
base = Path(vm["image"])


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


before = file_hash(base)
subprocess.run(
    [
        original.config["qemu_img"],
        "create",
        "-f",
        "qcow2",
        "-F",
        "qcow2",
        "-b",
        str(base),
        str(root / "work.qcow2"),
    ],
    env=original.environment,
    check=True,
    capture_output=True,
)
config = dict(original.config, vms=[dict(vm, image=str(root / "work.qcow2"))])
(root / "lab.json").write_text(json.dumps(config))
lab = Lab(root / "lab.json")
vm = config["vms"][0]


def cmd(command):
    r = lab.ssh(vm, command, timeout=180)
    return r.stdout.strip()


report = {
    "scope": "Advanced baseline overlay, offline USG integration; not official USG audit",
    "baseline_sha256": before,
    "events": [],
}


def event(name):
    report["events"].append(name)
    (root / "result.json").write_text(json.dumps(report, indent=2))
    print(name, flush=True)


try:
    lab.up(vm)
    event("baseline_booted")
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as t:
        for p in [
            repo / "guardian-usg.py",
            *list((repo / "tools/usg_integration").glob("*.py")),
            repo / "tests/fixtures/usg/synthetic.xml",
        ]:
            t.add(p, arcname=str(p.relative_to(repo)))
    command = [
        "ssh",
        "-F",
        "/dev/null",
        "-p",
        str(vm["port"]),
        "-i",
        config["ssh_key"],
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UserKnownHostsFile=" + config["known_hosts"],
        vm["user"] + "@127.0.0.1",
        "mkdir /home/tester/sg-usg-pilot && tar xzf - -C /home/tester/sg-usg-pilot",
    ]
    subprocess.run(command, input=data.getvalue(), capture_output=True, check=True)
    event("integration_installed")
    cmd(
        "cd sg-usg-pilot && python3 -c \"from tools.usg_integration.model import Provenance;import json;from pathlib import Path;p=Provenance(*(['unknown']*7),origin='simulation');Path('provenance.json').write_text(json.dumps(p.document()))\""
    )
    cli = "cd sg-usg-pilot && python3 guardian-usg.py --state /home/tester/sg-usg-pilot/state "
    a = json.loads(
        cmd(
            cli
            + "importar tests/fixtures/usg/synthetic.xml --provenance provenance.json"
        )
    )["id"]
    cmd(
        "cd sg-usg-pilot && python3 -c \"from pathlib import Path;p=Path('tests/fixtures/usg/synthetic.xml');Path('second.xml').write_bytes(p.read_bytes().replace(b'<result>fail</result>',b'<result>pass</result>'))\""
    )
    b = json.loads(cmd(cli + "importar second.xml --provenance provenance.json"))["id"]
    event("two_simulated_imports")

    def health():
        deadline = time.monotonic() + 180
        while True:
            try:
                assert (
                    json.loads(
                        cmd(
                            "curl --max-time 5 -fsS http://127.0.0.1:18765/health/ready"
                        )
                    )["status"]
                    == "ready"
                )
                break
            except (subprocess.CalledProcessError, AssertionError):
                if time.monotonic() > deadline:
                    raise
                time.sleep(3)
        assert cmd("sudo -u postgres psql -Atqc 'SELECT 1'") == "1"
        assert cmd("systemctl is-active ssh") == "active"

    health()
    boot = cmd("cat /proc/sys/kernel/random/boot_id")
    lab.down(vm)
    lab.up(vm)
    assert cmd("cat /proc/sys/kernel/random/boot_id") != boot
    assert json.loads(cmd(cli + "estado"))["id"] == b
    health()
    event("persistence_after_real_reboot")
    cmd(cli + "recuperar-selecao --expected " + b)
    boot = cmd("cat /proc/sys/kernel/random/boot_id")
    lab.down(vm)
    lab.up(vm)
    assert cmd("cat /proc/sys/kernel/random/boot_id") != boot
    assert json.loads(cmd(cli + "estado"))["id"] == a
    health()
    event("selection_rollback_after_second_reboot")
    cmd(cli + "relatorio /home/tester/sg-usg-pilot/human-report")
    report.update(
        status="passed",
        reboots=2,
        first=a,
        second=b,
        os_remediation_applied=False,
        official_usg_executed=False,
    )
finally:
    lab.down(vm)
    report["baseline_unchanged"] = file_hash(base) == before
    (root / "result.json").write_text(json.dumps(report, indent=2))
    assert report["baseline_unchanged"]
