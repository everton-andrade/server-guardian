"""Reproducible routing experiment; injected defects exist only in isolated copies."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("clean-probe", "tools/application_probe.py", None, None),
    (
        "json-type-regression",
        "tools/application_probe.py",
        "return type(actual) is type(expected) and actual == expected",
        "return actual == expected",
    ),
    (
        "credential-permissions",
        "tools/application_probe.py",
        "or info.st_mode & 0o077",
        "or False",
    ),
    (
        "approval-bypass",
        "tools/operator_flow.py",
        'if approval != plan["plan_hash"]:',
        "if False:",
    ),
    (
        "unmapped-change",
        "tools/project_intelligence.py",
        "if not isinstance(data, dict):",
        "if True:",
    ),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.is_relative_to(ROOT):
        raise ValueError("Benchmark output must be outside the source repository")
    out.mkdir(parents=True, exist_ok=False)
    results = []
    for name, source, before, after in CASES:
        copy = out / (name + "-source")
        shutil.copytree(
            ROOT,
            copy,
            ignore=shutil.ignore_patterns(
                ".git",
                "__pycache__",
                ".pytest_cache",
                ".mypy_cache",
                "dist",
                ".controller-venv",
                ".venv",
            ),
        )
        if before:
            file = copy / source
            text = file.read_text()
            assert text.count(before) == 1, (name, "mutation target changed")
            file.write_text(text.replace(before, after))
        row = dict(case=name, changed=source, runs={})
        for profile in ["full", "impact"]:
            folder = out / (name + "-" + profile)
            command = [
                sys.executable,
                str(copy / "guardian-test.py"),
                "--file",
                source,
                "--output",
                str(folder),
            ]
            if profile == "full":
                command.append("--full")
            execution = subprocess.run(
                command, cwd=copy, capture_output=True, text=True
            )
            (out / (name + "-" + profile + "-stdout.json")).write_text(execution.stdout)
            if not (folder / "summary.json").exists():
                raise RuntimeError(execution.stderr)
            data = json.loads((folder / "summary.json").read_text())
            # Documentation drift is a separate gate; do not credit it for detecting a defect.
            functional = [
                f
                for f in data["failure_ids"]
                if "test_documentation_matches_sources" not in f
            ]
            row["runs"][profile] = dict(
                counts=data["counts"],
                seconds=data["duration_seconds"],
                executed=sum(data["counts"].values()),
                log_bytes=data["log_utf8_bytes"],
                compact_bytes=len(execution.stdout.encode()),
                failure_ids=functional,
                selection=data["selection"],
            )
        full, impact = row["runs"]["full"], row["runs"]["impact"]
        row["same_functional_failures"] = set(full["failure_ids"]) == set(
            impact["failure_ids"]
        )
        row["test_reduction_percent"] = round(
            100 * (1 - impact["executed"] / full["executed"]), 2
        )
        row["compact_vs_full_log_reduction_percent"] = round(
            100 * (1 - impact["compact_bytes"] / full["log_bytes"]), 2
        )
        results.append(row)
        print(
            name,
            "same failures:",
            row["same_functional_failures"],
            "tests:",
            full["executed"],
            "->",
            impact["executed"],
            flush=True,
        )
        shutil.rmtree(copy)
    report = dict(
        schema_version=1,
        unit="UTF-8 bytes, not tokenizer counts",
        cases=results,
        scope="Four injected defects and one clean case. No proof of equivalent coverage for arbitrary changes. "
        "Full release tests and VM acceptance remain mandatory; all logs retained. No result cache reused.",
    )
    (out / "benchmark.json").write_text(json.dumps(report, indent=2))
    assert all(
        r["same_functional_failures"] for r in results
    ), "Selection lost a defect; do not expand routing"


if __name__ == "__main__":
    main()
