#!/usr/bin/env python3
"""Offline USG preparation/import. Never launches audit/fix."""
import argparse
import json
from pathlib import Path
from dataclasses import fields
from tools.usg_integration.adapter import Adapter
from tools.usg_integration.model import Provenance
from tools.usg_integration.parser import parse, LIMIT
from tools.usg_integration.store import Store, compare
from tools.usg_integration.report import render
from tools.usg_integration.planning import plan, check_approval


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/guardian-usg"
    )
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("preparar")
    imp = sub.add_parser("importar")
    imp.add_argument("xml", type=Path)
    imp.add_argument("--provenance", type=Path, required=True)
    sub.add_parser("estado")
    rep = sub.add_parser("relatorio")
    rep.add_argument("output", type=Path)
    comp = sub.add_parser("comparar")
    comp.add_argument("before")
    comp.add_argument("after")
    pl = sub.add_parser("planejar")
    pl.add_argument("candidates", type=Path)
    ap = sub.add_parser("validar-plano")
    ap.add_argument("proposal", type=Path)
    ap.add_argument("--approve", required=True)
    rb = sub.add_parser("recuperar-selecao")
    rb.add_argument("--expected", required=True)
    a = p.parse_args()
    if a.action == "preparar":
        print(json.dumps(Adapter().prepare(), ensure_ascii=False))
        return
    s = Store(a.state)
    try:
        if a.action == "importar":
            with a.xml.open("rb") as f:
                raw = f.read(LIMIT + 1)
            provenance = json.loads(a.provenance.read_text())
            if set(provenance) != {f.name for f in fields(Provenance)}:
                raise ValueError("Exact provenance schema required")
            result = dict(id=s.put(raw, parse(raw, Provenance(**provenance))))
        elif a.action == "estado":
            result = dict(id=s.active_id(), document=s.get())
        elif a.action == "relatorio":
            result = render(s.get(), a.output)
        elif a.action == "comparar":
            result = compare(s.get(a.before), s.get(a.after))
        elif a.action == "planejar":
            result = plan(s.get(), json.loads(a.candidates.read_text()))
        elif a.action == "validar-plano":
            result = check_approval(
                json.loads(a.proposal.read_text()), s.get(), a.approve
            )
        else:
            result = s.rollback(a.expected)
        print(json.dumps(result, ensure_ascii=False))
    finally:
        s.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        raise SystemExit(str(e))
