"""Operator workflow; delegates all privileged actions to existing contracts."""

import argparse
import fcntl
import html
import json
import os
from collections import Counter
from pathlib import Path

from control_plans import create_plan, run_plan, reconcile, connection, summary, store
from control_catalog import load
from controls_cli import remote
from fleet_service import fleet_document
from fleet_report import BATCH_LABEL
from orchestrator import validate_registry


def save(path, data):
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w") as out:
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def human_state(state):
    if state == "recovered_with_queued_peers":
        return "Recuperado; outras máquinas permanecem na fila"
    return BATCH_LABEL.get(state, f"Estado registrado: {state}")


def render_operation(view):
    counts = Counter(machine["status"] for machine in view["machines"])
    totals = " · ".join(
        html.escape(human_state(state)) + ": " + str(counts[state])
        for state in sorted(counts, key=str)
    )
    rows = "".join(
        "<tr><td>"
        + html.escape(machine["name"])
        + "</td><td>"
        + html.escape(human_state(machine["status"]))
        + "</td></tr>"
        for machine in view["machines"]
    )
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian — operação</title>
<style>body{{font:16px system-ui;max-width:960px;margin:32px auto;padding:16px}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:12px;border:1px solid #aaa;text-align:left}}
.resumo{{padding:16px;background:#eef5f2}}</style>
<h1>Resultado da operação</h1>
<p>{html.escape(view["control"])} · {html.escape(human_state(view["status"]))}</p>
<section class="resumo"><h2>Resumo das máquinas</h2>
<p>Total de máquinas: {len(view["machines"])}</p><p>{totals}</p></section>
<table><tr><th>Máquina</th><th>Situação</th></tr>{rows}</table>
<p>Se houver reboot pendente, reinicie pelo acesso administrativo e execute verificar antes de considerar a operação concluída.
Recuperação restaura configurações; não restaura bancos da aplicação.</p></html>"""


class Workflow:
    def __init__(self, directory):
        self.root = directory.resolve()
        self.group = self.root / "group.json"
        self.journal = self.root / "journal.sqlite"

    def initialize(self, source):
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_mode & 0o077:
            raise ValueError("Use a private directory with mode 0700")
        if self.group.exists():
            raise ValueError("Workspace already initialized")
        source = source.resolve()
        config = json.loads(source.read_text())
        registry = (source.parent / config["registry"]).resolve()
        raw = json.loads(registry.read_text())
        targets = (
            []
            if raw == {"schema_version": 1, "targets": []}
            else validate_registry(registry)
        )
        normalized = []
        for target in targets:
            target = dict(target)
            for key in (
                "ssh_config",
                "known_hosts",
                "controller_state",
                "agent_public",
            ):
                target[key] = str((registry.parent / target[key]).resolve())
            normalized.append(target)
        save(self.root / "targets.json", dict(schema_version=1, targets=normalized))
        config["registry"] = str(self.root / "targets.json")
        for spec in config.get("hardening", {}).values():
            for key in ("broker_pin", "controller_state", "ssh_config", "known_hosts"):
                if key in spec:
                    spec[key] = str((source.parent / spec[key]).resolve())
        # Existing http_json probes resolve credential paths in the controller cwd.
        for check in config.get("checks", []):
            if (
                check.get("headers_file")
                and not Path(check["headers_file"]).is_absolute()
            ):
                raise ValueError("Use absolute headers_file paths")
        save(self.group, config)
        return dict(
            status="initialized",
            machines=len(targets),
            next="audit; registration trust is inherited from supplied pinned identities",
        )

    def audit(self):
        doc, ok = fleet_document(self.group, self.journal, "collect", "before")
        save(self.root / "audit.json", doc)
        if not ok:
            raise ValueError("Audit or application check failed; inspect audit.json")
        return dict(status="audited", report=str(self.root / "audit.json"))

    def plan(self, control):
        from companies.platform.sectors.standards.execution import before_plan, bind
        before_plan(self.root, control)
        # Audit immediately before planning; never accept an old cached success.
        self.audit()
        plan = create_plan(self.group, self.journal, control, self.root / "plan.json")
        bind(self.root, control)
        return plan

    def apply(self, approval, *, policy_approval=None):
        from companies.platform.sectors.standards.execution import guard_apply
        guard_apply(self.root, approval, policy_approval)
        plan = json.loads((self.root / "plan.json").read_text())
        if approval != plan["plan_hash"]:
            raise ValueError("Approval must match the current plan hash")
        return run_plan(
            self.group, self.journal, self.root / "plan.json", True, "operator-cli"
        )

    def batch(self):
        plan = json.loads((self.root / "plan.json").read_text())
        with store(self.journal) as db:
            return summary(db, plan["id"])

    def verify(self):
        return reconcile(self.group, self.journal, self.batch()["plan"]["id"])

    def recover(self, confirm):
        if not confirm:
            raise ValueError("Recovery requires --confirm")
        with self.journal.with_suffix(".controls.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._recover(confirm)
        return self.verify()

    def _recover(self, confirm):
        if not confirm:
            raise ValueError("Recovery requires --confirm")
        batch = self.batch()
        config = json.loads(self.group.read_text())
        targets = {t["name"]: t for t in validate_registry(Path(config["registry"]))}
        entries = {t["name"]: t for t in batch["plan"]["targets"]}
        control = load(batch["plan"]["control"])
        outcomes = []
        for step in batch["steps"]:
            entry = entries[step["target"]]
            if step["status"] == "queued" or entry["decision"] != "apply":
                continue
            pin, state, operational = connection(
                config, self.group, targets[step["target"]]
            )
            receipt = remote(
                operational,
                state,
                pin,
                control,
                entry["transaction_id"],
                "rollback",
                batch["plan"]["plan_hash"],
                entry["initial"]["result"]["value_after"],
            )
            outcomes.append(dict(target=step["target"], receipt=receipt))
            # Persist each verified receipt before attempting another machine.
            save(self.root / "recovery.json", outcomes)
        return outcomes

    def report(self):
        batch = self.batch()
        view = dict(
            schema_version=1,
            batch=batch["id"],
            status=batch["status"],
            control=batch["plan"]["control"]["control_id"],
            machines=[
                dict(name=s["target"], status=s["status"]) for s in batch["steps"]
            ],
            guidance="Pending reboot is not completion. Reboot outside the broker, then verify. "
            "Use recover --confirm for the owned changes; keep console access.",
        )
        view["batch_status"] = batch["status"]
        if (
            any(s["status"] == "restored" for s in batch["steps"])
            and any(s["status"] == "queued" for s in batch["steps"])
            and all(s["status"] in ("restored", "queued") for s in batch["steps"])
        ):
            view["status"] = "recovered_with_queued_peers"
        save(self.root / "result.json", view)
        (self.root / "result.html").write_text(render_operation(view))
        return view


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("iniciar")
    init.add_argument("group", type=Path)
    sub.add_parser("cadastrar")
    sub.add_parser("auditar")
    plan = sub.add_parser("planejar")
    plan.add_argument("control")
    apply = sub.add_parser("aplicar")
    apply.add_argument("--approve", required=True)
    apply.add_argument("--policy-approve")
    sub.add_parser("verificar")
    recovery = sub.add_parser("recuperar")
    recovery.add_argument("--confirm", action="store_true")
    sub.add_parser("relatorio")
    args = parser.parse_args()
    flow = Workflow(args.state)
    try:
        if args.action == "iniciar":
            result = flow.initialize(args.group)
        elif args.action == "cadastrar":
            from fleet_enroll import enroll

            enroll(flow.group)
            result = dict(status="registered")
        elif args.action == "auditar":
            result = flow.audit()
        elif args.action == "planejar":
            result = flow.plan(args.control)
        elif args.action == "aplicar":
            result = flow.apply(args.approve, policy_approval=args.policy_approve)
        elif args.action == "verificar":
            result = flow.verify()
        elif args.action == "recuperar":
            result = flow.recover(args.confirm)
        else:
            result = flow.report()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.action in ("aplicar", "verificar") and result["status"] != "completed":
            return 2
        if args.action == "recuperar" and any(
            s["status"]
            not in ("restored", "queued", "verified", "verified_after_reboot")
            for s in result["steps"]
        ):
            return 2
        return 0
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(
            2,
            f"Operação interrompida: {type(exc).__name__}. Preserve o estado e confira os arquivos de evidência.\n",
        )
