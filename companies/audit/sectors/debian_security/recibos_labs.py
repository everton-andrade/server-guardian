"""Conferência offline dos recibos públicos da campanha Debian e Response."""

import json
import sys
import tarfile
from pathlib import Path

from companies.audit.api import verify_control_receipt


def verify(root):
    phases = {
        "status": "antes",
        "rebooted": "ativo",
        "restored": "revertido",
        "apply": "antes",
        "rollback": "ativo",
    }
    boots = {
        p: json.loads((root / p / "fase.json").read_text())["boot"]
        for p in set(phases.values())
    }
    controls = {}
    with tarfile.open(root / "recibos-publicos.tar.gz") as archive:

        def read(name):
            member = archive.getmember(name)
            if not member.isfile() or member.size > 1_000_000:
                raise ValueError(name)
            return json.load(archive.extractfile(member))

        pin = read("pin.json")
        controller = read("controller/identity.json")
        ids = (
            "SG-03-DMESG",
            "SG-03-FIFOS",
            "SG-03-HARDLINKS",
            "SG-03-KPTR",
            "SG-03-SUID-DUMPS",
        )
        names = archive.getnames()
        if len(names) != len(set(names)):
            raise ValueError("Recibos duplicados")
        expected = {"pin.json", "controller/identity.json"}
        for cid in ids:
            values = {}
            tx = None
            for label, phase in phases.items():
                file = f"{cid}-{label}.json"
                if (
                    label in ("apply", "rollback")
                    and values["status"] == values["rebooted"]
                ):
                    continue
                receipt = read(file)
                request = receipt["request"]
                result = verify_control_receipt(receipt, pin, controller, None)
                operation = label if label in ("apply", "rollback") else "status"
                if (
                    receipt["control"]["control_id"] != cid
                    or request["operation"] != operation
                    or result["boot_id"] != boots[phase]
                ):
                    raise ValueError(f"Escopo ou boot divergente: {file}")
                if tx is not None and tx != request["execution_id"]:
                    raise ValueError(f"Transação divergente: {file}")
                tx = request["execution_id"]
                values[label] = result["value_after"]
                expected.add(file)
            if (
                values["restored"] != values["status"]
                or values["rebooted"] != receipt["control"]["desired"]
            ):
                raise ValueError(f"Pós-condição divergente: {cid}")
            controls[cid] = values
        if set(names) != expected:
            raise ValueError("Conjunto inesperado de recibos")
    return dict(assinaturas_validas=True, recibos=len(expected) - 2, controles=controls)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
