"""Guided registration of an already provisioned SSH Agent in a selected group."""

import argparse
import fcntl
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from orchestrator import validate_registry
from sg00.security import RejectedRequest
from sg00.controller import exchange
from sg00.identity import read_public


def enroll(group):
    entry = {"name": input("Nome da VM: ").strip()}
    for key, prompt in [
        ("ssh_config", "Arquivo SSH com Host default"),
        ("known_hosts", "Arquivo known_hosts verificado"),
        ("controller_state", "Diretório da identidade do Controller"),
        ("agent_public", "Identidade pública verificada do Agent"),
    ]:
        entry[key] = str(
            Path(input(prompt + ": ").strip()).expanduser().resolve(strict=True)
        )
    enroll_entry(group, entry)
    print("VM cadastrada e auditoria assinada confirmada.")


def enroll_entry(group, entry):
    """Shared enrollment after explicit SSH/identity provisioning; never bootstrap trust."""
    config = json.loads(group.read_text())
    path = group.parent / config["registry"]
    entry = dict(entry)
    agent = read_public(Path(entry["agent_public"]), "agent")
    entry["server_id"] = agent["id"]
    with Path(str(path) + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        registry = (
            json.loads(path.read_text())
            if path.exists()
            else {"schema_version": 1, "targets": []}
        )
        if any(t["server_id"] == agent["id"] for t in registry["targets"]):
            raise ValueError("VM já cadastrada no grupo")
        registry["targets"].append(entry)
        with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
            json.dump(registry, tmp)
        staged = Path(tmp.name)
        try:
            validate_registry(staged)
            response = exchange(
                Path(entry["ssh_config"]),
                Path(entry["known_hosts"]),
                Path(entry["controller_state"]),
                agent,
            )
            if response["status"] != "success":
                raise ValueError("Agent não confirmou a auditoria de cadastro")
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)
    return entry["server_id"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grupo", type=Path)
    try:
        enroll(parser.parse_args().grupo)
    except (ValueError, OSError, KeyError, RejectedRequest) as exc:
        parser.exit(2, f"Cadastro interrompido: {exc}\n")
