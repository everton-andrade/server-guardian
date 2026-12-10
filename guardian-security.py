#!/usr/bin/env python3
"""Read-only roadmap, or explicit delegation to the existing enrolled workflow."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent


def main(argv=None):
    args=list(sys.argv[1:] if argv is None else argv)
    if args and args[0]=='operacao':
        # No new privileged protocol, installer, key format or rollback engine.
        return subprocess.call([sys.executable,str(ROOT/'guardian-ops.py'),*args[1:]])
    from companies.audit.sectors.debian_security.cli import main as audit_main
    return audit_main(args)


if __name__=='__main__':raise SystemExit(main())
