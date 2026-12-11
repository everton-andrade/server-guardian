"""Mantém um incidente real aberto durante o reboot da VM de laboratório."""

import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from companies.platform.api import accounts
from companies.response.api import incidents
from sg00.identity import identity_create
from tools.saas.machines import Machines


def boot():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def write_private_json(path, value):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(value, stream)


def prepare(root):
    root.mkdir(mode=0o700)
    platform = accounts(root / "platform")
    password = secrets.token_urlsafe(32)
    platform.bootstrap("owner", password)
    session = platform.auth.login("owner", password)
    org = platform.create_organization(session, "Laboratório")["id"]
    platform.create_user(session, org, "cliente", "admin", password)
    responder_password = secrets.token_urlsafe(32)
    operator = platform.create_user(session, org, "responder", "operator", responder_password)
    agent = root / "agent"
    identity_create(agent, "agent")
    identity_create(root / "controller", "controller")
    for name in ("ssh", "hosts"):
        (root / name).write_text("synthetic transport")
    machines = Machines(platform)
    connection = dict(
        ssh_config=root / "ssh",
        known_hosts=root / "hosts",
        controller_state=root / "controller",
        agent_public=agent / "identity.json",
    )
    invite = machines.invite(session, org, "estacao", connection)

    def synthetic(_ssh, _hosts, _state, identity, **options):
        return dict(
            status="success",
            server_id=identity["id"],
            request_id=str(uuid4()),
            result={"inventory": {"kernel": "synthetic"}},
        )

    with patch("sg00.controller.exchange", synthetic):
        machine = machines.enroll(session, invite["invite"])["id"]
    response = incidents(root / "response", root / "platform")
    write_private_json(root / "response/team.json", [operator["id"]])
    token = platform.auth.login("responder", responder_password, org)
    expiry = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
    case = response.open(token, org, machine, "LAB-R9", "Retomada após reboot", expiry)
    response.note(token, case["id"], "triage", "Aguardando retorno da máquina.")
    write_private_json(
        root / "private.json",
        dict(
            token=token,
            organization=org,
            responder_password=responder_password,
            case=case["id"],
            boot=boot(),
            events=response.show(token, case["id"])["events"],
            alert=response.alerts(token, case["id"]),
        ),
    )
    return dict(status="preparado", boot=boot())


def verify(root):
    state = json.loads((root / "private.json").read_text())
    response = incidents(root / "response", root / "platform")
    token = state["token"]
    renewed = False
    try:
        case = response.show(token, state["case"])
    except PermissionError:
        if "responder_password" not in state:
            raise
        platform = accounts(root / "platform")
        token = platform.auth.login("responder", state["responder_password"], state["organization"])
        if not token:
            raise PermissionError("O operador de laboratório não conseguiu renovar sua sessão.")
        case = response.show(token, state["case"])
        renewed = True
    alert = response.alerts(token, state["case"])
    if renewed:
        platform.auth.logout(token)
    # Um alerta inicial pode registrar seu próprio evento após a nota de triagem.
    before = state["events"]
    after = case["events"]
    checks = dict(
        novo_boot=boot() != state["boot"],
        aberto=not case["closed"],
        historico=after[: len(before)] == before,
        alerta=alert == state["alert"],
        sem_duplicata=sum(e["action"] == "triage" for e in after) == 1,
    )
    if not all(checks.values()):
        raise ValueError(checks)
    return dict(status="verificado", boot=boot(), checks=checks, novo_login=renewed)


def isolated_controllers(root):
    root.mkdir(mode=0o700)
    operators = []
    for client in ("A", "B"):
        directory = root / client
        prepare(directory)
        state = json.loads((directory / "private.json").read_text())
        response = incidents(directory / "response", directory / "platform")
        operators.append((response, state))
    refused = 0
    for index, (response, own) in enumerate(operators):
        foreign = operators[1 - index][1]
        if response.show(own["token"], own["case"])["closed"]:
            raise AssertionError("Caso de controle indisponível")
        for token, case in (
            (foreign["token"], own["case"]),
            (own["token"], foreign["case"]),
        ):
            try:
                response.show(token, case)
            except PermissionError:
                refused += 1
            else:
                raise AssertionError("Escopo cruzado aceito")
    identifiers = {
        json.loads((root / name / "controller/identity.json").read_text())["id"]
        for name in ("A", "B")
    }
    if len(identifiers) != 2:
        raise AssertionError("Identidades de Controller coincidentes")
    return dict(
        controllers_distintos=2,
        solicitacoes_cruzadas_recusadas=refused,
        transportes_de_agent="sintéticos",
        maquinas_homonimas=True,
    )


if __name__ == "__main__":
    os.umask(0o077)
    action, folder = sys.argv[1:]
    print(
        json.dumps(
            {"preparar": prepare, "conferir": verify, "isolar": isolated_controllers}[
                action
            ](Path(folder))
        )
    )
