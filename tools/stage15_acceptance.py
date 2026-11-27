"""Non-destructive acceptance of Module 00 in the existing Ubuntu lab.

All commands are fixed; neither shell nor user-provided commands are executed.
Output digests intentionally omit raw command output to minimize sensitive data.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATE = Path.home() / '.local/state/sg00-controller-lab-v03'
REPORT_DIR = STATE / 'acceptance'
PYTHON = ROOT / '.controller-venv/bin/python'

CHECKS = (
    ('unit_tests', ('bash', 'tests/run-stage1.sh'), 180),
    ('remote_security', ('./lab.sh', 'security-remote'), 120),
    ('key_governance_persistence', ('./lab.sh', 'security-keys-verify'), 120),
    ('manifest_integrity', ('./lab.sh', 'security-manifest'), 120),
    ('orchestration', ('./lab.sh', 'security-orchestration'), 120),
    ('transaction_fixture', ('./lab.sh', 'security-transactions'), 120),
    ('privilege_boundaries', ('./lab.sh', 'security-boundaries'), 120),
    ('remote_audit', ('./lab.sh', 'audit'), 120),
    ('unresolved_audits', ('./lab.sh', 'orchestration-unresolved'), 30),
)

LIMITATIONS = (
    'Validated only on the existing Ubuntu 22.04 Vagrant VM.',
    'Dedicated production Agent account and privileged broker not implemented.',
    'Production system configuration rollback has not been tested.',
    'No end-to-end integration with modules 01 through 07.',
    'Multi-server operation on distinct physical/virtual hosts not tested.',
    'The local report checksum is not an externally trusted signature.',
    'An administrator can rewrite local evidence history without an external checkpoint.',
)


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_output(name: str, output: str) -> bool:
    """Check semantic success, not only the process exit status."""
    if name == 'unit_tests':
        return ' passed' in output and ' failed' not in output
    if name == 'unresolved_audits':
        try:
            return json.loads(output)['unresolved'] == []
        except (KeyError, TypeError, ValueError):
            return False
    if name == 'remote_audit':
        try:
            doc = json.loads(output)
            manifest = doc['result']['evidence_manifest']
            return (doc['status'] == 'success'
                    and isinstance(doc['evidence_manifest_hash'], str)
                    and len(doc['evidence_manifest_hash']) == 64
                    and isinstance(manifest['signature'], str)
                    and bool(manifest['signature']))
        except (KeyError, TypeError, ValueError):
            return False
    if name == 'key_governance_persistence':
        return ('PASS: revoked Controller remains denied' in output
                and 'PASS: old rotated key remains denied' in output)
    if name == 'manifest_integrity':
        return ('PASS: consecutive manifest hashes form a valid chain' in output
                and 'PASS: tampered evidence manifest rejected' in output)
    if name == 'transaction_fixture':
        return ('PASS: interrupted transaction rolled back after coordinator restart' in output
                and 'PASS: third-party modification preserved; pending reconciliation' in output)
    return 'PASS:' in output and 'FAIL:' not in output


def perform(name: str, args: tuple[str, ...], timeout: int) -> dict[str, Any]:
    started = now_utc()
    try:
        completed = subprocess.run(
            args, cwd=ROOT, text=True, capture_output=True,
            timeout=timeout, check=False,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        passed = completed.returncode == 0 and check_output(name, stdout)
        error = None if passed else 'nonzero_exit_or_unexpected_result'
        return {
            'name': name, 'status': 'passed' if passed else 'failed',
            'exit_code': completed.returncode, 'error': error,
            'stdout_sha256': digest(stdout.encode()),
            'stderr_sha256': digest(stderr.encode()),
            'started_at': started, 'finished_at': now_utc(),
        }
    except subprocess.TimeoutExpired:
        return {
            'name': name, 'status': 'failed', 'exit_code': None,
            'error': 'timeout', 'stdout_sha256': None,
            'stderr_sha256': None, 'started_at': started,
            'finished_at': now_utc(),
        }
    except OSError:
        return {
            'name': name, 'status': 'failed', 'exit_code': None,
            'error': 'process_unavailable', 'stdout_sha256': None,
            'stderr_sha256': None, 'started_at': started,
            'finished_at': now_utc(),
        }


def atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError('Refusing symlink report directory')
    path.parent.chmod(0o700)
    fd, tmpname = tempfile.mkstemp(prefix='.sg00-', dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmpname, path)
    finally:
        if os.path.exists(tmpname):
            os.unlink(tmpname)


def report_paths() -> tuple[Path, Path]:
    return REPORT_DIR / 'stage15-report.json', REPORT_DIR / 'stage15-report.sha256'


def run_acceptance() -> int:
    if not PYTHON.is_file():
        print('FAIL: missing Controller virtual environment', file=sys.stderr)
        return 2
    entries = []
    for name, command, timeout in CHECKS:
        entry = perform(name, command, timeout)
        entries.append(entry)
        print(f"{'PASS' if entry['status'] == 'passed' else 'FAIL'}: {name}", flush=True)
    all_passed = all(entry['status'] == 'passed' for entry in entries)
    report = {
        'schema_version': 1, 'module': '00', 'environment': 'ubuntu-2204-vagrant',
        'generated_at': now_utc(),
        'result': 'lab_acceptance_passed' if all_passed else 'lab_acceptance_failed',
        'production_ready': False,
        'checks': entries,
        'unverified_scope': list(LIMITATIONS),
    }
    data = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode('utf-8')
    path, checksum = report_paths()
    atomic_bytes(path, data)
    atomic_bytes(checksum, (digest(data) + '  stage15-report.json\n').encode())
    print(f'INFO: report {path}')
    print('INFO: production_ready=false; see unverified_scope in report')
    return 0 if all_passed else 1


def verify_report() -> int:
    path, checksum_path = report_paths()
    try:
        data = path.read_bytes()
        expected_line = checksum_path.read_text(encoding='ascii').strip()
        expected_hash, filename = expected_line.split('  ', 1)
        report = json.loads(data)
        valid = (filename == path.name and digest(data) == expected_hash
                 and report['schema_version'] == 1
                 and report['module'] == '00'
                 and report['production_ready'] is False
                 and report['result'] in ('lab_acceptance_passed', 'lab_acceptance_failed')
                 and isinstance(report['checks'], list))
    except (OSError, ValueError, TypeError, KeyError, UnicodeError):
        valid = False
    print('PASS: local acceptance report checksum verified' if valid
          else 'FAIL: acceptance report missing or modified')
    if valid:
        print('INFO: SHA-256 is not a signature and does not prove external custody')
    return 0 if valid else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    return verify_report() if args.verify else run_acceptance()


if __name__ == '__main__':
    raise SystemExit(main())
