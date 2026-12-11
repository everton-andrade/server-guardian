"""Mede a VM já preparada. Executar na raiz do projeto como usuário de laboratório."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument(
        "--fixture", type=Path, default=Path("/opt/guardian-bench/fixture.py")
    )
    args = parser.parse_args()
    os.umask(0o077)
    args.destino.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    python = sys.executable
    commands = {
        "api.json": [python, str(args.fixture), "probe"],
        "sondas.json": [python, str(here / "sondas.py")],
        "exercicio.json": [python, str(here / "exercicio.py")],
        "componentes.log": [
            python,
            "-m",
            "companies.labs.sectors.validation.response45.componentes",
            str((args.destino / "junit.xml").resolve()),
        ],
        "api-final.json": [python, str(args.fixture), "probe"],
    }
    evidence = {
        "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "etapas": {},
    }
    for filename, cmd in commands.items():
        start = time.monotonic()
        with (args.destino / filename).open("w") as stream, (
            args.destino / (filename + ".err")
        ).open("w") as err:
            try:
                status = subprocess.run(
                    cmd, stdout=stream, stderr=err, timeout=600
                ).returncode
            except subprocess.TimeoutExpired:
                status = 124
        evidence["etapas"][filename] = {
            "exit": status,
            "segundos": round(time.monotonic() - start, 3),
        }
    (args.destino / "fase.json").write_text(json.dumps(evidence, indent=2))
    return int(any(v["exit"] for v in evidence["etapas"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
