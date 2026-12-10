"""Dentro da VM: sudo python3 evidencia.py. Exporta somente o resumo comparável."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

home = Path("/home/tester")
phases = {}
for label in ("raw", "before", "applied", "rebooted", "restored"):
    p = home / "results" / label
    report = (p / "lynis.dat").read_bytes()
    text = report.decode(errors="replace")
    row = {"boot": (p / "boot").read_text().strip(), "kernel": (p / "kernel").read_text().strip(),
           "index": int(re.search(r"^hardening_index=(\d+)$", text, re.M)[1]),
           "lynis": re.search(r"^lynis_version=(.+)$", text, re.M)[1],
           "lynis_sha256": hashlib.sha256(report).hexdigest(),
           "testes_lynis": len(set(re.findall(r"[A-Z]+-\d+", re.search(r"^tests_executed=(.+)$", text, re.M)[1]))),
           "avisos": sorted(set(re.findall(r"^warning\[\]=([^|\n]+)", text, re.M))),
           "sugestoes": sorted(set(re.findall(r"^suggestion\[\]=([^|\n]+)", text, re.M))),
           "coleta_portas_sha256": hashlib.sha256((p/"listeners").read_bytes()).hexdigest(),
           "sysctl": {k: int(v) for k, v in (s.split(" = ") for s in (p/"sysctl").read_text().splitlines())}}
    if label != "raw":
        row["deteccao"] = json.loads((p/"deteccao.json").read_text())
        row["api"] = json.loads((p/"api.json").read_text())
        row.update(json.loads((p/"visibility.json").read_text()))
        profiles = json.loads((p/"profiles/resultado.json").read_text())
        row["perfis"] = {pr["profile"]: pr["status"] for pr in profiles["profiles"]}
        row["alertas_perfis"] = [a["code"] for a in profiles["alerts"]]
        sec = json.loads((p/"security/resultado.json").read_text())
        row["diagnostico"] = dict(Counter(f["status"] for f in sec["findings"]))
        row["atencao"] = [{"id": f["id"],"titulo": f["title"]} for f in sec["findings"] if f["status"] == "attention"]
    # ss contém endereços locais da VM. Somente os bindings da API de exemplo entram no resumo.
    row["api_ouvindo"] = sorted(set(m.group(1) for m in re.finditer(
        r"(127\.0\.0\.1:18766|0\.0\.0\.0:18766|\[::\]:18766|\*:18766)\s", (p/"listeners").read_text())))
    phases[label] = row

b, a, r, end = [phases[k] for k in ("before","applied","rebooted","restored")]
desired = {c["parameter"]: c["desired"] for c in
           (json.loads(f.read_text()) for f in Path("/opt/guardian-bench/server-guardian/controls").glob("SG-*.json"))}
gates = {
    "cinco_controles": len(desired) == 5 and a["sysctl"] == r["sysctl"] == desired,
    "api_apenas_loopback": not phases["raw"]["api_ouvindo"] and all(v["api_ouvindo"] == ["127.0.0.1:18766"] for v in (b,a,r,end)),
    "dois_reboots": len({b["boot"],r["boot"],end["boot"]}) == 3 and b["boot"] == a["boot"],
    "rollback": end["sysctl"] == b["sysctl"],
    "api_e_restauracao": all(all(v["api"]["checks"].values()) for v in (b,a,r,end)),
    "deteccao_sintetica": all((v["deteccao"]["after_one"], v["deteccao"]["after_five"], v["deteccao"]["after_duplicate"]) == (0, 1, 1) for v in (b,a,r,end)),
    "mesmos_dados": len({v["api"]["sha256"] for v in (b,a,r,end)}) == 1,
    "efeito_kptr_reversivel": [v["kernel_symbols_visible_to_root"] for v in (b,a,r,end)] == [True,False,False,True],
}
identity = json.loads(Path("/opt/server-guardian-hardlinks/current/product-identity.json").read_text())
print(json.dumps(dict(schema=1, guardian=identity, fases=phases, criterios=gates), ensure_ascii=False, indent=2))
raise SystemExit(int(not all(gates.values())))
