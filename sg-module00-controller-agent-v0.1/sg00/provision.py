"""Explicit one-time identity enrollment; no automatic mutual trust."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .identity import identity_create, prepare_directory, read_public, write_new


def main() -> int:
    parser = argparse.ArgumentParser(description='Initialize isolated lab identities')
    actions = parser.add_subparsers(dest='action', required=True)
    controller = actions.add_parser('controller-init')
    controller.add_argument('--state', type=Path, required=True)
    agent = actions.add_parser('agent-init')
    agent.add_argument('--state', type=Path, required=True)
    agent.add_argument('--controller-public', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == 'controller-init':
        doc = identity_create(args.state, 'controller')
        print(json.dumps(doc, sort_keys=True))
        return 0
    if args.action == 'agent-init':
        controller_doc = read_public(args.controller_public, 'controller')
        prepare_directory(args.state)
        doc = identity_create(args.state, 'agent')
        write_new(args.state / 'controller.json',
                  json.dumps(controller_doc, sort_keys=True).encode())
        print(json.dumps(doc, sort_keys=True))
        return 0
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
