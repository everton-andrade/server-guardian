"""One product identity for all supported OS profiles and both installed roles."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIRECTORIES = ("companies", "holding", "tools", "sg-module00-controller-agent-v0.1", "controls", "blocks", "hardening", "modules", "intelligence", "platforms", "provisioning")


def runtime_files(root=ROOT):
    paths = list(root.glob("*.desktop")) + list(root.glob("guardian*.py")) + list(root.glob("guardian*.sh")) + [root / "release/product.json"]
    if (root / "_guardian_compat.py").exists():paths.append(root / "_guardian_compat.py")
    if (root / "release/acceptance-policy.json").exists():
        paths.append(root / "release/acceptance-policy.json")
    for directory in RUNTIME_DIRECTORIES:
        paths.extend(p for p in (root / directory).rglob("*") if p.is_file())
    return sorted(p for p in paths if not any(
        part in {"__pycache__", ".pytest_cache", ".git", "tests", "build", "dist", "venv", ".venv"} or part.endswith(".egg-info")
        for part in p.relative_to(root).parts
    ) and p.relative_to(root).as_posix() != "intelligence/STATE.json"
      and p.suffix not in {".pyc", ".zip", ".sqlite3"})


def identity(root=ROOT):
    product = json.loads((root / "release/product.json").read_text())
    if product.get("schema") != "sg.product.v1" or product.get("state_contract") != "sg00-state-v1":
        raise ValueError("Unsupported product identity")
    files = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in runtime_files(root)}
    encoded = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return dict(product, runtime_sha256=hashlib.sha256(encoded).hexdigest(), runtime_files=len(files))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(identity(args.root), ensure_ascii=False, indent=2))
