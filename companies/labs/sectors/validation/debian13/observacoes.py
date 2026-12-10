"""Verificações passivas e de contrato na VM Debian de referência."""
import json
import os
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

def run(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()

def http(path, method="GET"):
    request = Request("http://127.0.0.1:18766" + path, method=method)
    try:
        with urlopen(request, timeout=5) as response:
            return response.status
    except HTTPError as error:
        return error.code

def main():
    if os.getuid() != 0:
        raise SystemExit("A leitura da configuração efetiva requer root na VM de laboratório.")
    ssh = dict(line.split(" ", 1) for line in run("sshd","-T").splitlines() if " " in line)
    listeners = [line.split()[3] for line in run("ss","-ltnH").splitlines() if line.split()[3].endswith(":18766")]
    shadow_read = subprocess.run(["runuser","-u","nobody","--","test","-r","/etc/shadow"]).returncode
    with Path("/proc/kallsyms").open() as stream:
        hidden = not any(int(line.split()[0], 16) for line in stream)
    journal = run("journalctl","-u","guardian-fixture","-b","--no-pager","-o","cat")
    checks = {
        "api_disponivel": http("/health") == 200,
        "api_leitura_anonima_negada": http("/pedidos") == 401,
        "api_recurso_ausente": http("/inexistente") == 404,
        "api_metodo_sem_suporte_recusado": http("/pedidos","POST") in {405,501},
        "api_somente_loopback": listeners == ["127.0.0.1:18766"],
        "evento_http_401_no_journal": any('GET /pedidos HTTP/' in line and '" 401 ' in line for line in journal.splitlines()),
        "dados_sinteticos_restritos": subprocess.run(["runuser","-u","nobody","--","test","-r","/home/tester/.guardian-comparativo/pedidos.db"]).returncode == 1,
        "servico_api_sem_root": run("systemctl","show","guardian-fixture","--property=User","--value") == "tester",
        "ssh_senha_vazia_bloqueada": ssh["permitemptypasswords"] == "no",
        "shadow_restrito": shadow_read == 1,
        "ssh_sem_senha": ssh["passwordauthentication"] == "no",
        "ssh_root_desativado": ssh["permitrootlogin"] == "no",
        "ssh_x11_desativado": ssh["x11forwarding"] == "no",
        "ssh_agent_forwarding_desativado": ssh["allowagentforwarding"] == "no",
        "ssh_maxauthtries_ate_3": int(ssh["maxauthtries"]) <= 3,
        "shm_noexec": "noexec" in run("findmnt","-T","/dev/shm","-no","OPTIONS").split(","),
        "simbolos_kernel_ocultos": hidden,
        "fixtura_sem_elevacao": run("systemctl","show","guardian-fixture","--property=NoNewPrivileges","--value") == "yes",
        "fixtura_protege_kernel": run("systemctl","show","guardian-fixture","--property=ProtectKernelTunables","--value") == "yes",
    }
    print(json.dumps(dict(boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),checks=checks)))
if __name__ == "__main__":
    main()
