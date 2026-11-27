"""Transactional local Controller/Agent releases; trust and enrollment stay explicit."""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = "sg00-state-v1"


def atomic(path, data):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)
    sync(path.parent)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def manifest(source):
    names = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=source)
        .decode()
        .split("\0")
    )
    files = {
        n: hashlib.sha256((source / n).read_bytes()).hexdigest()
        for n in names
        if n and (source / n).is_file()
    }
    return dict(schema_version=1, state_contract=SCHEMA, files=files)


def validate(source, data):
    if data.get("schema_version") != 1 or data.get("state_contract") != SCHEMA:
        raise ValueError("Unsupported release/state contract")
    for name, digest in data["files"].items():
        path = source / name
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or path.is_symlink()
            or not path.resolve().is_relative_to(source.resolve())
        ):
            raise ValueError("Unsafe release path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Release content differs from manifest")


class Installer:
    def __init__(self, prefix):
        if prefix.is_symlink():
            raise ValueError("Symlink prefix refused")
        self.prefix = prefix.resolve()
        self.prefix.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = self.prefix.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError(
                "Prefix must be owned by caller and not writable by others"
            )
        self.pending = self.prefix / "pending.json"
        self.active = self.prefix / "active.json"

    def switch(self, release):
        path = self.prefix / "current.next"
        path.unlink(missing_ok=True)
        path.symlink_to("releases/" + release, target_is_directory=True)
        os.replace(path, self.prefix / "current")
        sync(self.prefix)

    def activate(self, release, role):
        if self.pending.exists():
            raise ValueError("Recover pending transaction first")
        old = json.loads(self.active.read_text()) if self.active.exists() else None
        if old and old["role"] != role:
            raise ValueError("Use separate prefixes for Controller and Agent")
        record = dict(release=release, role=role, state_contract=SCHEMA)
        atomic(self.pending, dict(old=old, new=record))
        self.switch(release)
        atomic(self.active, dict(record, previous=old["release"] if old else None))
        self.pending.unlink()
        sync(self.prefix)

    def recover(self):
        if not self.pending.exists():
            return dict(status="no_pending_transaction")
        journal = json.loads(self.pending.read_text())
        old = journal["old"]
        if old:
            self.switch(old["release"])
            atomic(self.active, old)
        else:
            (self.prefix / "current").unlink(missing_ok=True)
            self.active.unlink(missing_ok=True)
        self.pending.unlink()
        sync(self.prefix)
        return dict(status="recovered_previous_activation")

    def rollback(self):
        if self.pending.exists():
            raise ValueError("Recover pending transaction first")
        active = json.loads(self.active.read_text())
        if not active.get("previous"):
            raise ValueError("No previous release")
        previous = self.prefix / "releases" / active["previous"]
        metadata = json.loads((previous / "release.json").read_text())
        if metadata["state_contract"] != active["state_contract"]:
            raise ValueError("Schema compatibility review required")
        self.health(previous, active["role"])
        self.activate(active["previous"], active["role"])
        return dict(status="previous_code_activated", state_restored=False)

    @staticmethod
    def health(release, role):
        module = "sg00.agent" if role == "agent" else "sg00.controller"
        subprocess.run(
            [
                str(release / "venv/bin/python"),
                "-c",
                "import cryptography, pydantic, sg00.security",
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [str(release / "venv/bin/python"), "-m", module, "--help"],
            check=True,
            capture_output=True,
        )
        if role == "controller":
            subprocess.run(
                [
                    str(release / "venv/bin/python"),
                    str(release / "src/guardian-ops.py"),
                    "--help",
                ],
                check=True,
                capture_output=True,
            )

    def install(self, source, role, wheelhouse=None):
        if self.pending.exists():
            raise ValueError("Recover pending transaction first")
        data = json.loads((source / "release-manifest.json").read_text())
        validate(source, data)
        if shutil.disk_usage(self.prefix).free < 512 * 1024 * 1024:
            raise ValueError("At least 512 MiB free required")
        release_id = hashlib.sha256(
            json.dumps([role, data], sort_keys=True).encode()
        ).hexdigest()
        release = self.prefix / "releases" / release_id
        if not (release / "ready").exists():
            if release.exists():
                shutil.rmtree(release)
            tree = release / "src"
            tree.mkdir(parents=True)
            for name in data["files"]:
                destination = tree / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, destination)
                destination.chmod(0o644)
                if (
                    hashlib.sha256(destination.read_bytes()).hexdigest()
                    != data["files"][name]
                ):
                    raise ValueError("Source changed while staging release")
            subprocess.run(
                [sys.executable, "-m", "venv", str(release / "venv")],
                check=True,
                capture_output=True,
            )
            command = [
                str(release / "venv/bin/pip"),
                "install",
                "--disable-pip-version-check",
            ]
            if wheelhouse:
                command += ["--no-index", "--find-links", str(wheelhouse)]
            command += [str(tree / "sg-module00-controller-agent-v0.1")]
            subprocess.run(command, check=True, capture_output=True)
            self.health(release, role)
            atomic(
                release / "release.json",
                dict(state_contract=SCHEMA, role=role, manifest=data),
            )
            (release / "ready").touch()
            sync(release)
        self.health(release, role)
        if (
            self.active.exists()
            and json.loads(self.active.read_text())["release"] == release_id
        ):
            return dict(status="already_installed", release=release_id)
        self.activate(release_id, role)
        return dict(status="activated", release=release_id, state_restored=False)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prefix", type=Path, required=True)
    sub = p.add_subparsers(dest="action", required=True)
    install = sub.add_parser("install")
    install.add_argument("--source", type=Path, required=True)
    install.add_argument("--role", choices=["controller", "agent"], required=True)
    install.add_argument("--wheelhouse", type=Path)
    sub.add_parser("recover")
    sub.add_parser("rollback")
    sub.add_parser("status")
    sub.add_parser("diagnosticar")
    args = p.parse_args()
    try:
        instance = Installer(args.prefix)
        with (instance.prefix / "install.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.action == "diagnosticar":
                result = dict(
                    python=platform.python_version(),
                    system=platform.system(),
                    free_bytes=shutil.disk_usage(instance.prefix).free,
                    minimum_free_bytes=512 * 1024 * 1024,
                    venv_available=importlib.util.find_spec("venv") is not None,
                    ssh_available=shutil.which("ssh") is not None,
                    pending_activation=instance.pending.exists(),
                    note="Checks local prerequisites only; no connectivity or trust was verified",
                )
            elif args.action == "install":
                result = instance.install(
                    args.source.resolve(), args.role, args.wheelhouse
                )
            elif args.action == "recover":
                result = instance.recover()
            elif args.action == "rollback":
                result = instance.rollback()
            else:
                result = dict(
                    active=(
                        json.loads(instance.active.read_text())
                        if instance.active.exists()
                        else None
                    ),
                    pending=instance.pending.exists(),
                )
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError):
        p.exit(
            2,
            "Instalação interrompida. Estado preservado; verifique pré-requisitos e use status/recover.\n",
        )


if __name__ == "__main__":
    main()
