"""Controller-side real SG02 signature and release check (read-only on VM).

Imports the real SG00 signing API only through the existing client_final CLI.
SG00's broker receipt remains irrelevant to file authorization until its real
transaction contract is approved.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
VM_BASE = "/home/vagrant/sg02-evidence/"
MAX_REMOTE = 32 * 1024 * 1024
ARTIFACTS = {
    "before": "before.json",
    "after": "after.json",
    "evidence": "evidence.json",
    "declaration": "declaration.json",
    "output": "client-final.md",
}


def _run(argv: list[str], timeout: int = 600) -> subprocess.CompletedProcess[bytes]:
    """Bound each subprocess and inspect the exit code."""
    result = subprocess.run(
        argv, cwd=ROOT, capture_output=True, check=False, timeout=timeout,
    )
    if result.returncode:
        # Preserve a bounded, field-minimized terminal diagnostic. Never
        # expose full snapshots, SSH payloads, or private material.
        lines = result.stdout.decode("utf-8", errors="replace").splitlines()
        summary = next((line for line in reversed(lines)
                        if line.startswith("SG02_")), "missing_summary")
        raise RuntimeError(
            f"Command failed with exit {result.returncode}: {summary[:220]}"
        )
    return result


def _save(path: Path, data: bytes) -> None:
    """Store exclusive 0600 evidence; do not overwrite previous runs."""
    if not data or len(data) > MAX_REMOTE:
        raise ValueError("Empty or excessive remote evidence")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _fetch(target: Path) -> dict[str, Path]:
    """Read fixed files from the VM; never accept custom remote shell text."""
    paths = {}
    for name, filename in ARTIFACTS.items():
        command = "sudo -n cat " + VM_BASE + filename
        result = _run(["vagrant", "ssh", "-c", command], timeout=90)
        if len(result.stdout) > MAX_REMOTE:
            raise ValueError("Remote evidence too large")
        # Preserve the VM's report unchanged; it may have been rendered
        # with different optional context or an older report version.
        path = target / ("client-final-vm.md" if name == "output" else filename)
        _save(path, result.stdout)
        paths[name] = target / filename if name == "output" else path
    return paths


def _command(action: str, paths: dict[str, Path], signature: Path,
             execution_id: str, context: Path | None = None) -> list[str]:
    argv = [sys.executable, "-m", "modules.module_02.client_final", action]
    for name, path in paths.items():
        argv += ["--" + name, str(path)]
    argv += ["--signed-envelope", str(signature),
             "--execution-id", execution_id]
    if context is not None:
        argv += ["--signed-context", str(context)]
    return argv


def main() -> int:
    """Sign actual VM artifacts, verify, then execute the full release gate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signed-context", type=Path)
    args = parser.parse_args()
    execution_id = str(uuid4())
    try:
        base = Path.home() / ".local/share/server-guardian/sg02"
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        if base.is_symlink() or not base.is_dir():
            raise ValueError("Unsafe evidence directory")
        target = base / execution_id
        target.mkdir(mode=0o700)
        paths = _fetch(target)
        signature = target / "signed-envelope.json"
        # Create the canonical report from exactly the same local artifacts
        # that sign and verify-signed will consume. Do not overwrite the VM
        # report; it remains at client-final-vm.md for forensic comparison.
        create_argv = _command(
            "create", paths, signature, execution_id, args.signed_context,
        )
        _run(create_argv, timeout=120)
        for action in ("sign", "verify-signed"):
            _run(_command(action, paths, signature, execution_id,
                          args.signed_context), timeout=120)
        argv = [sys.executable, "-m", "modules.module_02.release_validation",
                "--signed"]
        for name, path in paths.items():
            argv += ["--" + name, str(path)]
        argv += ["--signed-envelope", str(signature)]
        if args.signed_context is not None:
            argv += ["--signed-context", str(args.signed_context)]
        result = _run(argv, timeout=1200)
        lines = result.stdout.decode("utf-8", errors="replace").splitlines()
        matches = [line for line in lines if line.startswith("SG02_RELEASE=")]
        if len(matches) != 1 or not matches[0].startswith(
            "SG02_RELEASE=PASS "
        ) or " signed=yes authorization_verified=no" not in matches[0]:
            raise ValueError("Signed release gate not approved")
        print("SG02_SIGNED_EVIDENCE=PASS authorization_verified=no")
        print(matches[0])
        return 0
    except (OSError, ValueError, RuntimeError, UnicodeError,
            subprocess.TimeoutExpired) as error:
        print(f"SG02_SIGNED_EVIDENCE=FAIL reason={type(error).__name__} "
              f"detail={str(error)[:220]!r}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
