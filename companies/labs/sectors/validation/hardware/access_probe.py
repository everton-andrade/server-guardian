"""Controle negativo com uma conta local sem privilégio na VM descartável."""
import errno
import json
import os
from pathlib import Path
import pwd

FIXTURE = Path("/home/tester/.guardian-comparativo")


def inspect():
    if os.geteuid() != pwd.getpwnam("nobody").pw_uid:
        raise RuntimeError("Sonda exige a conta de teste sem privilégio")
    with Path("/etc/os-release").open("rb") as stream:
        readable = bool(stream.read(1))
    results = {}
    for name in ("pedidos.db", "client-token"):
        try:
            with (FIXTURE / name).open("rb"):
                results[name] = "acessível"
        except OSError as error:
            results[name] = "recusado" if error.errno in (errno.EPERM, errno.EACCES) else "inconclusivo"
    return {"controle_publico_legivel": readable, "arquivos": results}


if __name__ == "__main__":
    answer = inspect()
    print(json.dumps(answer, ensure_ascii=False))
    raise SystemExit(not answer["controle_publico_legivel"] or set(answer["arquivos"].values()) != {"recusado"})
