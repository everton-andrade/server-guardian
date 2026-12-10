"""Observação local privilegiada. Descarta nomes e endereços dos símbolos."""
import json
from pathlib import Path

with Path("/proc/kallsyms").open() as f:
    visible = any(int(line.split()[0], 16) != 0 for line in f)
print(json.dumps({"kernel_symbols_visible_to_root": visible}))
