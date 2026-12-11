"""Executa os contratos reais selecionados pelo catálogo. Uso a partir da raiz."""

from companies.pentest.api import catalog
import os
import subprocess
import sys
from pathlib import Path


def main(destination):
    rows = catalog()
    tests = sorted({test for row in rows for test in row["testes"]})
    env = os.environ.copy()
    paths = [
        str(Path(p).resolve())
        for p in (".", "tools", "sg-module00-controller-agent-v0.1")
    ]
    env["PYTHONPATH"] = os.pathsep.join(paths + [env.get("PYTHONPATH", "")])
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--import-mode=importlib",
            "--junitxml",
            destination,
            *tests,
        ],
        env=env,
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
