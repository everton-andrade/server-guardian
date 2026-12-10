"""Compara relatórios reais do Labs. Use diretórios A, B e R de uma mesma série."""
import argparse
import hashlib
import json
from pathlib import Path
import re

def read(root, name):
    return json.loads((root/name).read_text())

def metrics(root):
    contents=(root/"lynis.dat").read_bytes()
    text=contents.decode(errors="replace")
    tests=re.search(r"^tests_executed=(.+)$",text,re.M)[1]
    return {"index":int(re.search(r"^hardening_index=(\d+)$",text,re.M)[1]),
            "versao":re.search(r"^lynis_version=(.+)$",text,re.M)[1],"ids":sorted(set(tests.strip("|").split("|"))),
            "avisos":sorted(set(re.findall(r"^warning\[\]=([^|\n]+)",text,re.M))),
            "sha256":hashlib.sha256(contents).hexdigest()}

def compare(root):
    phases={}
    for key in ("A","B","P","R"):
        p=root/key
        phases[key]={"lynis":metrics(p),"api":read(p,"api.json"),"deteccao":read(p,"deteccao.json"),
                     **read(p,"observacoes.json"),"alertas_perfis":len(read(p,"alertas.json"))}
    a,b,p,r=phases.values()
    if any(set(row["checks"])!=set(a["checks"]) for row in (b,p,r)):
        raise ValueError("Baterias diferentes")
    def changed(x,y,target):
        return sorted(k for k in x if x[k]!=y[k] and y[k] is target)
    return {"fases":phases,"melhoraram":changed(a["checks"],b["checks"],True),
            "regrediram":changed(a["checks"],b["checks"],False),
            "restauracao_dos_criterios":a["checks"]==r["checks"],
            "boots_distintos":len({row["boot"] for row in phases.values()})==4,
            "mesmos_dados":len({row["api"]["sha256"] for row in phases.values()})==1,
            "contratos_api":all(all(row["api"]["checks"].values()) for row in phases.values()),
            "deteccao_offline":all([row["deteccao"][k] for k in ("after_one","after_five","after_duplicate")]==[0,1,1] for row in phases.values())}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir",type=Path)
    result=compare(parser.parse_args().dir)
    print(json.dumps(result,indent=2,ensure_ascii=False))
