"""Reviewable test contracts; this inventory never grants execution permission."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT),
    str(ROOT / "tools"),
    str(ROOT / "sg-module00-controller-agent-v0.1"),
]
from control_catalog import Catalog
from lab.ubuntu_profile_trial import STEPS
from lab.ubuntu_report_trial import FILE_STEPS, MODE_STEPS

DEPENDENCIES = {
    "AUTH-9262": ["package:libpam-pwquality", "review:PAM/password policy"],
    "BOOT-5264": [
        "services:sg-reference-api,sg-reference-provider",
        "profile:synthetic API only",
    ],
    "DBS-1828": ["package:postgresql", "discover:installed cluster version/name", "review:existing owner/group and ACL"],
    "PKGS-7370": ["package:debsums", "service:cron"],
    "PKGS-7370-COMPAT": ["PKGS-7370"],
    "FINT-4350": ["package:aide", "trusted baseline ceremony", "service activation"],
    "FINT-4315": ["FINT-4350"],
    "ACCT-9626": ["package:sysstat", "timer activation"],
    "ACCT-9628": ["package:auditd", "kernel:audit support", "rule loading"],
    "ACCT-BOOT": ["ACCT-9628", "update-grub", "boot recovery access"],
    "ACCT-BACKLOG": ["ACCT-BOOT"],
    "HRDN-7230": ["package:rkhunter", "review:findings", "timer activation"],
    "HRDN-7222": ["package:binutils", "profile:no unprivileged builds"],
    "FILE-7524-CRONTAB": ["package:cron"],
    "SSH-7408": [
        "review:administrative access/forwarding",
        "sshd syntax check",
        "timed recovery",
    ],
    "BANN-7130": ["sshd syntax check", "service reload"],
    "KRNL-6000": [
        "review:network topology/kernel parameter reversibility",
        "boot verification",
    ],
}

CONSOLIDATE = {
    "FINT-4315": "FINT-4350",
    "PKGS-7370-COMPAT": "PKGS-7370",
    "FILE-7524-CRONTAB": "FILE-7524",
    "ACCT-BOOT": "ACCT-9628",
    "ACCT-BACKLOG": "ACCT-9628",
}


def inventory():
    rows = []
    for c in Catalog().controls:
        rows.append(
            dict(
                id=c.id,
                version=c.declaration["version"],
                route="signed_broker",
                family="sysctl",
                resource=c.parameter,
                desired=c.desired,
                scope=c.declaration["scope"],
                prerequisites=[
                    "Selected platform; qualification requires that platform's evidence",
                    "Guardian enrollment",
                    "pinned SSH/broker identities",
                    "signed controller intent",
                ],
                apply="Shared reviewed executor; select this control only",
                verify="Value, owned file, signed receipt, application invariants and new boot",
                recovery="Existing shared journal/local root recovery; cross-boot recovery requires reboot",
                qualification="Requires actual fresh-case evidence; unit tests are not homologation",
                declaration=c.declaration,
            )
        )
    declarations = {
        **STEPS,
        **FILE_STEPS,
        **MODE_STEPS,
        "PKGS-7370": {"/etc/default/debsums": None},
        "PKGS-7370-COMPAT": {"/etc/default/debsums": None},
        "ACCT-9626": {"/etc/default/sysstat": None},
    }
    for identifier, changes in sorted(declarations.items()):
        rows.append(
            dict(
                id=identifier,
                proposed_product_control=CONSOLIDATE.get(identifier, identifier),
                route="maintainer_experiment_only",
                family=(
                    "permissions" if identifier in MODE_STEPS else "files_or_profile"
                ),
                resources=sorted(changes),
                prerequisites=DEPENDENCIES.get(
                    identifier, ["review:workload applicability"]
                ),
                apply="NOT AVAILABLE through Controller/Agent; lab fixture only",
                verify="Needs per-family syntax, ownership, application and reboot checks",
                recovery="Mode recovery exercised for selected cases; complete file/service/package recovery not qualified",
                qualification="blocked_product_route",
                blocking=[
                    "reviewed shared executor",
                    "durable interrupted-operation journal",
                    "complete metadata/ACL/xattrs handling",
                    "existing signed intent and receipt integration",
                    "conflict resolver",
                    "fresh apply/repeat/reboot/recover qualification",
                ],
            )
        )
    by_path = {}
    for row in rows:
        for resource in row.get("resources", []):
            by_path.setdefault(resource, []).append(row["id"])
    conflicts = [
        dict(
            resource=p,
            controls=ids,
            policy="Explicit ownership/dependency ordering; do not merge or overwrite silently",
        )
        for p, ids in sorted(by_path.items())
        if len(ids) > 1
    ]
    return dict(
        schema_version=1,
        controls=rows,
        shared_resources=conflicts,
        unit_tests="Filesystem/schema checks and complete regression; not real-machine homologation",
        known_test_dependencies=[
            "official Ubuntu image with pinned checksum",
            "QEMU",
            "APT authenticated repositories",
            "offline wheelhouse",
            "host capacity",
        ],
        experimental_refactor=[
            "1. Separate semantic control from package installation, file changes and service activation.",
            "2. Add reviewed executors for files/permissions/services/packages with full rollback contracts.",
            "3. Preserve current signatures, broker authorization, replay protection and evidence verification.",
            "4. Add dependency DAG and shared-resource ownership before offering controls independently.",
            "5. Qualify each control fresh, then combinations and group pilot failure, before publishing execution eligibility.",
        ],
    )


def write(output):
    output.mkdir(parents=True, exist_ok=True)
    data = inventory()
    (output / "contracts.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2)
    )
    lines = [
        "# Contratos e bloqueios dos controles",
        "",
        "Inventário de teste; não concede autorização de execução. Homologação exige evidência real separada dos testes unitários.",
        "",
        "| Controle | Rota atual | Requisitos |",
        "|---|---|---|",
    ]
    for row in data["controls"]:
        lines.append(
            "| "
            + row["id"]
            + " | "
            + row["route"]
            + " | "
            + "; ".join(row["prerequisites"])
            + " |"
        )
    lines += ["", "## Recursos compartilhados", ""]
    for conflict in data["shared_resources"]:
        lines.append(
            "- "
            + conflict["resource"]
            + ": "
            + ", ".join(conflict["controls"])
            + ". Exige propriedade/ordem explícitas."
        )
    lines += ["", "## Consolidar etapas históricas antes de integrar", ""]
    for old, new in CONSOLIDATE.items():
        lines.append(
            "- "
            + old
            + " deve integrar "
            + new
            + ", sem virar outro botão/controle do produto."
        )
    lines += [
        "",
        "Para login.defs, cada chave precisa de propriedade lógica própria: rollback de UMASK não pode desfazer PASS_MIN_DAYS/PASS_MAX_DAYS. O piloto atual usa backup de arquivo inteiro e não qualifica essa composição para clientes.",
        "",
        "## Plano incremental dos experimentais",
        "",
    ] + data["experimental_refactor"]
    (output / "CONTRATOS.md").write_text("\n".join(lines) + "\n")
    return data


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    write(args.output)
