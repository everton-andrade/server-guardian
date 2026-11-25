"""Export only public Rocky test records; refuse incomplete or mismatched data."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from .verify_rocky_qualification import verify, check_summary, ROOT


def export(matrix, candidate, output, source=ROOT):
    matrix, output, source = matrix.resolve(), output.resolve(), source.resolve()
    if output.is_relative_to(matrix) or matrix.is_relative_to(output):
        raise ValueError("Keep public export separate from private VM state")
    with zipfile.ZipFile(candidate) as archive:
        manifest = json.loads(archive.read("server-guardian/release-manifest.json"))
        selected = {}
        for name, digest in manifest["files"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe source manifest path")
            if "/tests/" in name:
                continue
            runtime = name.startswith(("tools/", "hardening/", "modules/", "sg-module00-controller-agent-v0.1/")) and name.endswith((".py", ".sh", "pyproject.toml"))
            declaration = name.startswith("controls/SG-") and name.endswith(".json")
            entry = name.startswith("guardian") and name.endswith(".py")
            application = name.startswith("lab/reference_api/") and name.endswith((".py", ".sql", ".lock", ".sh"))
            if runtime or declaration or entry or application or name == "lab/rocky_password_trial.py":
                if hashlib.sha256(archive.read("server-guardian/" + name)).hexdigest() != digest:
                    raise ValueError("Candidate differs from its manifest")
                selected[name] = digest
    summary = json.loads((matrix / "summary.json").read_text())
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != summary["artifact_sha256"]:
        raise ValueError("Candidate differs from tested artifact")
    summary["qualified_control_ids"] = sorted(Path(n).stem for n in selected if n.startswith("controls/SG-") and n.endswith(".json"))
    summary["scope"] = "Prepared clean checkpoint per case; private identities reused; not fresh identities per case or independent certification"
    check_summary(summary)
    output.mkdir(mode=0o755, parents=True, exist_ok=False)
    roots = list(matrix.glob("cases/*/reports"))
    if (matrix / "reports").exists():
        roots.append(matrix / "reports")
    for folder in roots:
        for path in folder.rglob("*"):
            if path.is_symlink() or not path.resolve().is_relative_to(matrix):
                raise ValueError("Evidence symlink refused")
            if not path.is_file() or path.suffix not in {".json", ".html", ".txt"}:
                continue
            data = path.read_bytes()
            if b"-----BEGIN PRIVATE KEY-----" in data or b"-----BEGIN OPENSSH PRIVATE KEY-----" in data:
                raise ValueError("Private key in public records")
            destination = output / path.relative_to(matrix)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    probes = list((output / "cases/password/reports").glob("*/password-probe-source.json"))
    if len(probes) != 1:
        raise ValueError("Native password probe provenance missing")
    helper = "lab/rocky_password_acceptance.py"
    selected[helper] = json.loads(probes[0].read_text())["sha256"]
    probe = json.loads((output / "reports/native-controller-agent/native-authorization-probe-source.json").read_text())
    if probe["path"] != "lab/rocky_cross_vm.py" or probe["status"] != "passed":
        raise ValueError("Native authorization probe provenance invalid")
    selected[probe["path"]] = probe["sha256"]
    for name, digest in selected.items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Current source differs from native candidate: " + name)
    (output / "sources.json").write_text(json.dumps(selected, indent=2) + "\n")
    (output / "matrix.json").write_text(json.dumps(summary, indent=2) + "\n")
    checksums = {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "files.json").write_text(json.dumps(checksums, indent=2) + "\n")
    result = verify(output, source)
    (output / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    checksums["verification.json"] = hashlib.sha256((output / "verification.json").read_bytes()).hexdigest()
    (output / "files.json").write_text(json.dumps(checksums, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(export(args.matrix, args.candidate, args.output, args.source), indent=2))


if __name__ == "__main__":
    main()
