"""Simulate a user updating the Controller with real packages and persistent state.

Uses a copied historical operation for reports and a local old-Agent process for
protocol compatibility. Does not change the original lab, SSH, or hardening.
"""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path


AUDIT = """import json,subprocess,sys
from pathlib import Path
from sg00.identity import read_public
from sg00.security import request_new,verify_response
from server_guardian_core.canonical import canonical_json
controller,agent,agent_python=map(Path,sys.argv[1:])
public=read_public(agent/'identity.json','agent')
request=request_new(controller,public)
reply=subprocess.run([str(agent_python),'-m','sg00.agent','--state',str(agent)],
    input=canonical_json(request),capture_output=True,check=True)
result=verify_response(reply.stdout.strip(),request,public)
assert result['status']=='success'
print(json.dumps(dict(status='verified',server_id=result['server_id'])))
"""


def extract(artifact, destination):
    with zipfile.ZipFile(artifact) as archive:
        for name in archive.namelist():
            if not (destination / name).resolve().is_relative_to(destination.resolve()):
                raise ValueError("Unsafe archive path")
        archive.extractall(destination)
    return destination / "server-guardian"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--operation", type=Path, required=True)
    parser.add_argument("--controller-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    private = output / "private"
    private.mkdir(mode=0o700)
    reports = output / "reports"
    reports.mkdir()
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    old_source = extract(args.old, private / "Versão anterior")
    new_source = extract(args.new, private / "Versão nova")
    prefix = private / "Programa Guardian"
    data = private / "Dados do usuário"
    data.mkdir(mode=0o700)
    operation = data / "operation"
    operation.mkdir(mode=0o700)
    for name in (
        "group.json",
        "targets.json",
        "plan.json",
        "recovery.json",
        "audit.json",
    ):
        if (args.operation / name).exists():
            shutil.copy2(args.operation / name, operation / name)
    source = sqlite3.connect(
        args.operation.resolve().joinpath("journal.sqlite").as_uri() + "?mode=ro",
        uri=True,
    )
    destination = sqlite3.connect(operation / "journal.sqlite")
    source.backup(destination)
    destination.close()
    source.close()
    controller = data / "controller"
    shutil.copytree(args.controller_state, controller)
    agent = data / "old-agent"
    results = []

    def run(argv, expected=0):
        result = subprocess.run(
            [str(a) for a in argv],
            cwd=private,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if result.returncode != expected:
            raise RuntimeError("Command failed; " + result.stderr[-1200:])
        return result.stdout

    def release():
        return (prefix / "current").resolve(strict=True)

    def installer(source, role="controller", expected=0, initial=False):
        current = None if initial else release()
        python = sys.executable if initial else current / "venv/bin/python"
        script = (
            old_source / "guardian-install.py"
            if initial
            else current / "src/guardian-install.py"
        )
        result = run(
            [
                python,
                script,
                "--prefix",
                prefix,
                "install",
                "--source",
                source,
                "--role",
                role,
            ],
            expected,
        )
        return json.loads(result) if expected == 0 else None

    def snapshot():
        return {
            str(p.relative_to(data)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in data.rglob("*")
            if p.is_file() and p.name not in ("result.html", "result.json")
        }

    def report(name):
        current = release()
        result = json.loads(
            run(
                [
                    current / "venv/bin/python",
                    current / "src/guardian-ops.py",
                    "--state",
                    operation,
                    "relatorio",
                ]
            )
        )
        for suffix in ("html", "json"):
            shutil.copy2(
                operation / ("result." + suffix), reports / (name + "." + suffix)
            )
        return result

    def audit():
        return json.loads(
            run(
                [
                    release() / "venv/bin/python",
                    "-c",
                    AUDIT,
                    controller,
                    agent,
                    old_agent_python,
                ]
            )
        )

    def event(name, **values):
        results.append(dict(stage=name, status="passed", **values))
        (reports / "events.json").write_text(json.dumps(results, indent=2))
        print(name, "PASS", flush=True)

    first = installer(old_source, initial=True)
    old_release = release()
    old_agent_python = old_release / "venv/bin/python"
    assert first["status"] == "activated"
    before = report("antes")
    assert before["status"] == "recovered_with_queued_peers"
    assert all(m["status"] == "restored" for m in before["machines"])
    run(
        [
            old_agent_python,
            "-m",
            "sg00.provision",
            "agent-init",
            "--state",
            agent,
            "--controller-public",
            controller / "identity.json",
        ]
    )
    audit()
    event("old_version_installed_and_running", release=old_release.name)
    snapshot_before = snapshot()
    feature = new_source / "tools/operator_flow.py"
    original = feature.read_bytes()
    feature.write_bytes(original + b"\n# Simulated corrupted download\n")
    installer(new_source, expected=2)
    assert release() == old_release and snapshot() == snapshot_before
    assert not (prefix / "pending.json").exists()
    feature.write_bytes(original)
    event("corrupted_update_refused_without_changing_active_version")
    update = installer(new_source)
    new_release = release()
    assert update["status"] == "activated" and new_release != old_release
    assert snapshot() == snapshot_before
    after = report("depois")
    assert after["status"] == "restored"
    assert set(before) == set(after)
    assert all(before[k] == after[k] for k in before if k != "status")
    page = (reports / "depois.html").read_text()
    assert "Resumo das máquinas" in page and "Total de máquinas: 1" in page
    assert "Restaurado" in page and "permanecem na fila" not in page
    assert snapshot() == snapshot_before
    audit()
    event(
        "updated_feature_verified_and_state_preserved",
        release=new_release.name,
        schema_version=after["schema_version"],
        corrected_json_field="status",
    )
    before_rollback = snapshot()
    run(
        [
            new_release / "venv/bin/python",
            new_release / "src/guardian-install.py",
            "--prefix",
            prefix,
            "rollback",
        ]
    )
    assert release() == old_release and snapshot() == before_rollback
    rolled = report("rollback")
    assert rolled == before
    audit()
    event("code_rollback_and_old_agent_compatibility_verified")
    before_retry = snapshot()
    installer(new_source)
    assert release() == new_release and snapshot() == before_retry
    restored = report("reaplicado")
    assert restored == after
    same = installer(new_source)
    assert same["status"] == "already_installed" and snapshot() == before_retry
    audit()
    event("update_reapplied_and_repeat_is_idempotent")
    summary = dict(
        schema_version=1,
        status="passed",
        events=results,
        old_artifact_sha256=hashlib.sha256(args.old.read_bytes()).hexdigest(),
        new_artifact_sha256=hashlib.sha256(args.new.read_bytes()).hexdigest(),
        old_release=old_release.name,
        new_release=new_release.name,
        data_preserved=True,
        sql_migration=False,
        external_agent_version="old release",
        scope="Controller user installation in isolated directories, real copied historical operation, local signed old-Agent process. No SSH, VM reboot or new hardening in this round.",
    )
    (reports / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
