"""Human and machine views preserve all original outcomes."""

import html
import json
from pathlib import Path
from collections import Counter


def render(document, output):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    summary = dict(
        document, counts=dict(Counter(r["result"] for r in document["rules"]))
    )
    (root / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    rows = "".join(
        "<tr><td>"
        + html.escape(r["id"])
        + "</td><td>"
        + html.escape(r["result"])
        + "</td></tr>"
        for r in document["rules"]
    )
    (root / "result.html").write_text(
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Guardian — XCCDF</title><style>body{font:16px/1.6 system-ui;margin:30px}td,th{padding:8px;border-bottom:1px solid #ccc}</style><h1>Resultado XCCDF importado</h1><p>Escopo: '
        + html.escape(document["scope"])
        + "</p><p>Não é certificação nem qualificação automática. Exceções não transformam falhas em aprovação. Nenhuma nota CIS foi calculada.</p><table><tr><th>Regra</th><th>Resultado original</th></tr>"
        + rows
        + "</table></html>"
    )
    return summary
