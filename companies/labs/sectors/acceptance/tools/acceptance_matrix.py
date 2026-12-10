"""Fail-closed release gate; native evidence is never inferred from unit tests."""
import argparse
import hashlib
import json
from pathlib import Path
from release_identity import ROOT, identity


def hash_file(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def gate(directory, root=ROOT):
    policy = json.loads((root/'release/acceptance-policy.json').read_text())
    product = identity(root)
    missing = []
    profiles = {}
    for name, platform in policy['profiles'].items():
        path = directory/(name+'.json')
        issues = []
        try:
            report = json.loads(path.read_text())
            if (report.get('schema') != 'sg.acceptance.result.v1' or report.get('profile') != name
                    or report.get('native') is not True or report.get('status') != 'passed'
                    or report.get('runtime_sha256') != product['runtime_sha256']
                    or report.get('product_version') != product['version']):
                issues.append('native_identity_or_status')
            if report.get('os_id') != platform['os_id'] or report.get('version_id') != platform['version_id']:
                issues.append('operating_system')
            for key in ('roles','controls'):
                if sorted(report.get(key,[])) != sorted(policy[key]): issues.append(key)
            required = policy['common_checks'] + (policy['desktop_checks'] if platform['gui'] else [])
            for check in required:
                record = report.get('checks',{}).get(check,{})
                if not verify_evidence(directory, record): issues.append(check)
            boots = report.get('boot_ids',[])
            from uuid import UUID
            try:
                if len(set(boots)) < 3: raise ValueError('Need apply and rollback reboot observations')
                for boot in boots: UUID(boot)
            except (ValueError, TypeError): issues.append('distinct_real_boots')
        except (OSError, ValueError, TypeError, KeyError):
            issues.append('missing_or_invalid_report')
        profiles[name] = dict(ready=not issues, missing=issues)
        missing.extend(name+':'+issue for issue in issues)
    try:
        fleet = json.loads((directory/'fleet.json').read_text())
        if (fleet.get('runtime_sha256') != product['runtime_sha256'] or fleet.get('native') is not True
                or fleet.get('status') != 'passed' or len(set(fleet.get('machine_ids',[]))) < 2):
            missing.append('fleet:identity_or_separation')
        for key in policy['fleet_checks']:
            if not verify_evidence(directory, fleet.get('checks',{}).get(key,{})): missing.append('fleet:'+key)
    except (OSError, ValueError, TypeError): missing.append('fleet:missing_or_invalid_report')
    return dict(schema='sg.acceptance.gate.v1', ready=not missing, product=product,
                profiles=profiles, missing=missing,
                trust='Local evidence hashes only; native assertions require review of their producer and signed receipts.')


def verify_evidence(directory, record):
    if not isinstance(record, dict) or record.get('status') != 'passed': return False
    name = record.get('evidence')
    if not isinstance(name,str): return False
    path = directory/name
    if Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink(): return False
    if not path.resolve().is_relative_to(directory.resolve()): return False
    try: return hash_file(path) == record.get('sha256')
    except OSError: return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--allow-pending', action='store_true', help='Inventory only; never authorizes a release')
    args = p.parse_args()
    result = gate(args.directory, args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result['ready'] and not args.allow_pending: p.exit(2)
