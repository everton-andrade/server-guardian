"""Conservative local test routing; all logs remain available off-context."""

import argparse
import hashlib
import json
import os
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


def select(changed, full=False):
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


def run(changed, output, full=False):
    if any(not (ROOT / p).resolve().is_relative_to(ROOT) for p in changed):
        raise ValueError("Changed files must be inside the repository")
    selected, reason = select(changed, full)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    env = os.environ.copy()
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
    start = time.monotonic()
    with (output / "pytest.log").open("wb") as log:
        result = subprocess.run(
            command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT
        )
    counts = dict(passed=0, failed=0, errors=0, skipped=0)
    failures = []
    try:
        tree = ET.parse(output / "junit.xml")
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
    summary = dict(
        schema_version=1,
        status=(
            "passed"
            if result.returncode == 0 and not counts["errors"] and counts["passed"]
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
    compact = dict(
        status=summary["status"],
        counts=counts,
        duration_seconds=summary["duration_seconds"],
        failures=len(failures),
        details=str(output / "summary.json"),
    )
    return summary, compact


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
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    changed = args.file if args.file is not None else changed_files(args.base)
    summary, compact = run(changed, args.output.resolve(), args.full)
    print(json.dumps(compact, ensure_ascii=False, separators=(",", ":")))
    return 0 if summary["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
