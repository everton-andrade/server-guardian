"""Conservative local test routing; all logs remain available off-context."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARDS = [
    "tests/test_p2_signed_policy.py",
    "tests/test_p2_execution_receipts.py",
    "tests/test_vm_receipt_isolation.py",
]
ROUTES = {
    "tools/application_probe.py": [
        "tests/test_application_probe.py",
        "tests/test_control_plans.py",
        "tests/test_persistent_sysctl.py",
        "tests/test_project_intelligence.py",
    ],
    "tools/operator_flow.py": [
        "tests/test_operator_flow.py",
        "tests/test_control_plans.py",
    ],
}


BATTERIES = {
    'pentest': ['tests/pentest','tests/test_holding_architecture.py'],
    'response': ['tests/response','tests/test_holding_architecture.py'],
    'quick': ['tests/policies','tests/audit/test_compliance_profiles.py','tests/labs/test_validation_tiers.py'],
    'standards': ['tests/policies'],
    'compliance': ['tests/audit/test_compliance_profiles.py'],
    'platform': ['tests/policies','tests/saas','tests/test_control_plans.py','tests/test_persistent_sysctl.py','tests/test_holding_architecture.py'],
    'labs': ['tests/labs','tests/test_replicas.py','tests/test_fresh_acceptance_guards.py','tests/test_isolated_lab_guards.py','tests/test_desktop_lab.py','tests/test_holding_architecture.py'],
    'audit': ['tests/audit','modules/module_02/tests','modules/module_07/tests','tests/test_holding_architecture.py'],
    'commerce': ['tests/commerce','modules/module_08/tests','tests/test_holding_architecture.py'],
    'training': ['tests/saas/training', 'tests/saas/test_cli.py'],
    'auth': ['tests/saas/test_authentication.py', 'tests/test_controller_auth.py'],
    'tenants': ['tests/saas/test_tenants.py'],
    'cli': ['tests/saas/test_cli.py'],
    'persistence': ['tests/saas/test_persistence.py'],
    'block': ['tests/saas'],
    'neighbors': ['tests/saas', 'tests/test_controller_auth.py'],
    'full': [],
}
SAAS_ROUTES = ['guardian-saas.py'] + ['tools/saas/' + name + '.py' for name in
    ('__init__', 'models', 'storage', 'authentication', 'service', 'cli', 'operations_schema', 'machines', 'rollouts', 'remote_adapter', 'reports', 'monitor', 'cli_operations','diagnostic_policy','diagnostic_view','local_diagnostics','access_review','access_checks','recovery_check')]
for path in SAAS_ROUTES:
    ROUTES[path] = ['tests/saas', 'tests/test_controller_auth.py', 'tests/test_control_plans.py', 'tests/test_persistent_sysctl.py', 'tests/test_group_rollback.py']
for path in ['guardian-training-demo.py','intelligence/training-contract.json','lab/training_cli_acceptance.py','lab/training_browser_acceptance.py','lab/training_update_acceptance.py'] + ['tools/saas/training/'+name+'.py' for name in ('__init__','schema','validation','service','mail','worker','exercises','reports','comparison','privacy','cli','web','web_views')] + ['tests/saas/training/'+name+'.py' for name in ('test_training','test_smtp','test_web','test_demo')]:
    ROUTES[path]=['tests/saas/training','tests/saas/test_cli.py','tests/saas/test_persistence.py','tests/saas/test_tenants.py','tests/test_project_intelligence.py']
for path in ('tools/project_intelligence.py','tools/test_runner.py','tools/saas_checks.py','tools/dev_state.py','tools/context_metrics.py','intelligence/pilot.json','intelligence/saas-contract.json','tests/test_dev_optimization.py','tests/test_test_runner.py','tests/test_project_intelligence.py'):
    ROUTES[path] = ['tests/test_dev_optimization.py','tests/test_test_runner.py','tests/test_project_intelligence.py','tests/saas']
for path in ('tests/saas/conftest.py', 'tests/saas/test_authentication.py', 'tests/saas/test_tenants.py',
             'tests/saas/test_cli.py', 'tests/saas/test_persistence.py'):
    ROUTES[path] = ['tests/saas', 'tests/test_controller_auth.py', 'tests/test_control_plans.py', 'tests/test_persistent_sysctl.py', 'tests/test_group_rollback.py']


def selection(changed, full=False, battery=None):
    if battery is None:
        return select(changed, full)
    if battery not in BATTERIES:
        raise ValueError('Unknown test battery')
    if full or battery == 'full':
        return [], 'full: explicit battery'
    return sorted(set(GUARDS + BATTERIES[battery])), 'explicit battery plus mandatory security guards'


def select(changed, full=False):
    from holding.layout import logical_path
    changed=[logical_path(path,ROOT) for path in changed]
    if full or not changed or any(p not in ROUTES for p in changed):
        return [], "full: explicit, empty selection or unmapped change"
    return (
        sorted(set(GUARDS + [test for p in changed for test in ROUTES[p]])),
        "curated impact plus mandatory security guards",
    )


def changed_files(base):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).decode().split("\0")

    return sorted(
        set(
            p
            for p in git("diff", "--name-only", "-z", base)
            + git("ls-files", "--others", "--exclude-standard", "-z")
            if p
        )
    )


def junit_counts(path):
    counts = dict(passed=0, failed=0, errors=0, skipped=0)
    failures = []
    try:
        tree = ET.parse(path)
        for case in tree.iter("testcase"):
            kind = (
                "failed"
                if case.find("failure") is not None
                else (
                    "errors"
                    if case.find("error") is not None
                    else ("skipped" if case.find("skipped") is not None else "passed")
                )
            )
            counts[kind] += 1
            if kind in ("failed", "errors"):
                failures.append(
                    case.attrib.get("classname", "")
                    + "::"
                    + case.attrib.get("name", "")
                )
    except (OSError, ET.ParseError):
        counts["errors"] += 1
    return counts, failures


def run(changed, output, full=False, battery=None):
    if any(not (ROOT / p).resolve().is_relative_to(ROOT) for p in changed):
        raise ValueError("Changed files must be inside the repository")
    selected, reason = selection(changed, full, battery)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(
        str(ROOT / p) for p in [".", "tools", "sg-module00-controller-agent-v0.1"]
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--import-mode=importlib",
        "--junitxml=" + str(output / "junit.xml"),
    ] + selected
    from tools.dev_state import checkout
    source_checkout = checkout()
    start = time.monotonic()
    with (output / "pytest.log").open("wb") as log:
        result = subprocess.run(
            command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT
        )
    counts, failures = junit_counts(output / "junit.xml")
    summary = dict(
        schema_version=1,
        checkout=source_checkout,
        environment=dict(python=platform.python_version(),interpreter=sys.executable),
        battery=battery,
        status=(
            "passed"
            if result.returncode == 0 and not counts["errors"] and not counts["failed"] and counts["passed"]
            else "failed_or_inconclusive"
        ),
        scope="Local pytest only; never replaces release, VM or reboot acceptance",
        changed=changed,
        selection=selected or ["FULL"],
        reason=reason,
        counts=counts,
        exit_code=result.returncode,
        duration_seconds=round(time.monotonic() - start, 3),
        failure_ids=failures,
        log="pytest.log",
        junit="junit.xml",
        log_utf8_bytes=(output / "pytest.log").stat().st_size,
        evidence_sha256={name: hashlib.sha256((output/name).read_bytes()).hexdigest() if (output/name).exists() else None for name in ("pytest.log", "junit.xml")},
        source_hashes={
            p: (
                hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                if (ROOT / p).is_file()
                else None
            )
            for p in changed
        },
    )
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    )
    # Small stdout; detailed failure IDs and traces are fetched only when needed.
    compact = compact_summary(summary, output)
    return summary, compact


def compact_summary(summary, output):
    return dict(status=summary['status'], counts=summary['counts'], duration_seconds=summary['duration_seconds'],
                failures=len(summary['failure_ids']), details=str(Path(output)/'summary.json'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changed", action="store_true")
    parser.add_argument("--base", default="HEAD")
    parser.add_argument(
        "--file",
        action="append",
        help="Explicit experimental scope; not an automatic release approval",
    )
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--battery", choices=BATTERIES)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    changed = args.file if args.file is not None else (changed_files(args.base) if args.changed or (args.battery is None and not args.full) else [])
    summary, compact = run(changed, args.output.resolve(), args.full, args.battery)
    print(json.dumps(compact, ensure_ascii=False, separators=(",", ":")))
    return 0 if summary["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
