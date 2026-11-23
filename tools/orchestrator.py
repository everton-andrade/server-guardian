"""Module 00 stages 9/10: read-only multi-target audit orchestration.

Host-side only. Target list is explicit and each entry is independently pinned.
No command execution is accepted from configuration.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any
from uuid import UUID, uuid4

from sg00.controller import exchange
from sg00.evidence_chain import check
from sg00.identity import read_public
from sg00.security import RejectedRequest

MAX_TARGETS = 32
MAX_WORKERS = 4
STATES = ('planned', 'running', 'success', 'failed', 'pending_reconciliation')
TRANSITIONS = {
    'planned': {'running', 'failed'},
    'running': {'success', 'failed', 'pending_reconciliation'},
    'success': set(), 'failed': set(), 'pending_reconciliation': set(),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def safe_file(path: Path) -> Path:
    result = path.expanduser().resolve(strict=True)
    if not result.is_file():
        raise ValueError('Expected an existing regular file')
    return result


def validate_registry(path: Path) -> list[dict[str, Any]]:
    data = json.loads(safe_file(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or set(data) != {'schema_version', 'targets'}:
        raise ValueError('Invalid target registry schema')
    if data['schema_version'] != 1 or not isinstance(data['targets'], list):
        raise ValueError('Unsupported registry format')
    if not 1 <= len(data['targets']) <= MAX_TARGETS:
        raise ValueError('Invalid target count')
    seen: set[str] = set()
    result = []
    for item in data['targets']:
        expected = {'name', 'server_id', 'ssh_config', 'known_hosts',
                    'controller_state', 'agent_public'}
        if not isinstance(item, dict) or set(item) != expected:
            raise ValueError('Invalid target entry')
        name = item['name']
        if (not isinstance(name, str) or not 1 <= len(name) <= 40
                or not all(c.isalnum() or c in '-_' for c in name)):
            raise ValueError('Invalid target name')
        if name in seen:
            raise ValueError('Duplicate target name')
        seen.add(name)
        try:
            target_id = str(UUID(item['server_id']))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError('Invalid server ID') from exc
        agent_public = safe_file(Path(item['agent_public']))
        if read_public(agent_public, 'agent')['id'] != target_id:
            raise ValueError('Pinned Agent identity does not match server ID')
        ssh = safe_file(Path(item['ssh_config']))
        hosts = safe_file(Path(item['known_hosts']))
        controller_state = Path(item['controller_state']).expanduser().resolve(strict=True)
        if not controller_state.is_dir() or not (controller_state / 'private.key').is_file():
            raise ValueError('Invalid controller identity path')
        result.append(dict(name=name, server_id=target_id, ssh_config=ssh,
                           known_hosts=hosts, controller_state=controller_state,
                           agent_public=agent_public))
    return result


class Journal:
    """SQLite audit journal with atomic, validated status transitions."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        self.path = path
        with self.connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS observations (run_id TEXT, target TEXT, response TEXT NOT NULL, PRIMARY KEY(run_id,target))")
            connection.execute('CREATE TABLE IF NOT EXISTS executions ('
                               'run_id TEXT NOT NULL, target TEXT NOT NULL, '
                               'server_id TEXT NOT NULL, status TEXT NOT NULL, '
                               'created_at TEXT NOT NULL, updated_at TEXT NOT NULL, '
                               'request_id TEXT, error_code TEXT, '
                               'PRIMARY KEY(run_id,target))')

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=20)
        os.chmod(self.path, 0o600)
        connection.execute('PRAGMA busy_timeout=20000')
        return connection

    def create(self, run_id: str, target: dict[str, Any]) -> None:
        now = utc_now()
        with self.connect() as connection:
            connection.execute('INSERT INTO executions '
                               '(run_id,target,server_id,status,created_at,updated_at) '
                               'VALUES (?,?,?,?,?,?)',
                               (run_id, target['name'], target['server_id'],
                                'planned', now, now))

    def transition(self, run_id: str, target: str, before: str, after: str,
                   *, request_id: str | None = None, error_code: str | None = None, response: dict | None = None) -> None:
        if after not in TRANSITIONS.get(before, set()):
            raise ValueError('Forbidden execution state transition')
        with self.connect() as connection:
            cursor = connection.execute(
                'UPDATE executions SET status=?,updated_at=?,request_id=?,error_code=? '
                'WHERE run_id=? AND target=? AND status=?',
                (after, utc_now(), request_id, error_code, run_id, target, before))
            if response is not None:
                connection.execute("INSERT INTO observations VALUES (?,?,?)",
                                   (run_id, target, json.dumps(response)))
            if cursor.rowcount != 1:
                raise ValueError('Stale or missing execution state')

    def rows(self, run_id: str) -> list[dict[str, str | None]]:
        with self.connect() as connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute('SELECT * FROM executions WHERE run_id=? ORDER BY target',
                                        (run_id,))
            return [dict(item) for item in cursor.fetchall()]

    def unresolved(self) -> list[dict[str, str | None]]:
        with self.connect() as connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute(
                "SELECT * FROM executions WHERE status IN ('planned','running',"
                "'pending_reconciliation') ORDER BY created_at")
            return [dict(item) for item in cursor.fetchall()]


def audit_target(journal: Journal, run_id: str, target: dict[str, Any]) -> None:
    name = target['name']
    journal.transition(run_id, name, 'planned', 'running')
    try:
        agent = read_public(target['agent_public'], 'agent')
        response = exchange(target['ssh_config'], target['known_hosts'],
                            target['controller_state'], agent)
        if response.get('status') != 'success' or response.get('server_id') != target['server_id']:
            raise ValueError('Invalid success response')
        result = response.get('result')
        if not isinstance(result, dict):
            raise ValueError('Missing signed evidence')
        check(result.get('evidence_manifest'),
              response.get('evidence_manifest_hash'),
              result.get('inventory'), response['request_id'],
              response['server_id'], agent)
        journal.transition(run_id, name, 'running', 'success',
                           request_id=response['request_id'], response=response)
    except (RejectedRequest, OSError, ValueError, KeyError) as error:
        # A transport error may occur after the Agent executed a request.
        # Without a verified response the outcome is unknown; never call it failed.
        uncertain = isinstance(error, RejectedRequest) and str(error) in {
            'SSH timeout', 'SSH or Agent rejected operation',
        }
        status = 'pending_reconciliation' if uncertain else 'failed'
        code = 'transport_outcome_unknown' if uncertain else 'verification_failed'
        journal.transition(run_id, name, 'running', status, error_code=code)


def run(registry: Path, journal_path: Path, workers: int) -> dict[str, Any]:
    if not 1 <= workers <= MAX_WORKERS:
        raise ValueError('Worker count must be between 1 and 4')
    targets = validate_registry(registry)
    journal = Journal(journal_path)
    run_id = str(uuid4())
    return run_targets(targets, journal, workers, run_id)


def run_targets(targets, journal, workers, run_id):
    for target in targets:
        journal.create(run_id, target)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(audit_target, journal, run_id, target): target
                   for target in targets}
        for future in as_completed(futures):
            future.result()
    return {'run_id': run_id, 'results': journal.rows(run_id)}


def main() -> int:
    parser = argparse.ArgumentParser(description='Read-only Module 00 orchestrator')
    parser.add_argument('--registry', type=Path)
    parser.add_argument('--journal', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--unresolved', action='store_true')
    args = parser.parse_args()
    try:
        if args.unresolved:
            output = {'unresolved': Journal(args.journal).unresolved()}
        else:
            if args.registry is None:
                parser.error('--registry is required for audit')
            output = run(args.registry, args.journal, args.workers)
        print(json.dumps(output, sort_keys=True, indent=2))
        return 0 if all(item['status'] == 'success'
                        for item in output.get('results', [])) else 2
    except (ValueError, OSError, sqlite3.Error, json.JSONDecodeError) as error:
        print(f'ERROR: {type(error).__name__}; refusing execution', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
