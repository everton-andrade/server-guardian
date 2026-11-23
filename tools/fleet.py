"""Controller fleet operations."""
import argparse
import json
import sys
from pathlib import Path

from fleet_report import export
from fleet_service import fleet_document, probe, report, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["collect", "retry", "sample", "report"])
    parser.add_argument("group", type=Path, help="Group JSON with name, registry and checks")
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--phase", choices=["before", "after", "routine"], default="routine")
    parser.add_argument("--stale-hours", default=24, type=int)
    parser.add_argument("--export-dir", type=Path, help="Nova pasta para HTML e JSON")
    args = parser.parse_args()
    doc, ok = fleet_document(args.group, args.journal, args.action, args.phase, args.stale_hours)
    if args.export_dir:
        export(doc, args.export_dir)
    print(json.dumps(doc, ensure_ascii=False, indent=2))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
