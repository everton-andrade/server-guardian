#!/usr/bin/env python3
"""Repeat group auditing and an offline-target fault using the same prepared VMs."""
import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from manage import Lab
from fleet_service import fleet_document
from fleet_report import export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    journal = lab.root / "frota" / "journal.sqlite"
    output = lab.root / "results" / str(uuid4())
    output.mkdir(parents=True, mode=0o700)
    for name in ("aplicacoes", "bancos"):
        doc, ok = fleet_document(lab.root / (name + ".json"), journal, "collect", "before")
        assert ok and all(m["status"] == "current" for m in doc["machines"])
        export(doc, output / (name + "-online"))
        print(name, "PASS online signed audit", flush=True)
    victim = next(vm for vm in lab.config["vms"] if vm["name"] == "noble")
    try:
        lab.down(victim)
        doc, ok = fleet_document(lab.root / "aplicacoes.json", journal, "collect", "after")
        assert not ok
        state = {m["name"]: m["status"] for m in doc["machines"]}
        assert state == {"ubuntu": "current", "noble": "pending"}
        export(doc, output / "offline")
        print("PASS offline VM isolated; peer audit complete", flush=True)
    finally:
        lab.up(victim)
    doc, ok = fleet_document(lab.root / "aplicacoes.json", journal, "retry")
    assert ok and all(m["status"] == "current" for m in doc["machines"])
    run = doc["rounds"][-1]["run_id"]
    touched = {m["name"] for m in doc["machines"] if m["history"][-1]["run_id"] == run}
    assert touched == {"noble"}
    export(doc, output / "recovered")
    print("PASS retry contacted only pending VM", flush=True)
    print(output, flush=True)


if __name__ == "__main__":
    main()
