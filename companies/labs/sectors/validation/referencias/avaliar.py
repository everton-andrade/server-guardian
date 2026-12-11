"""Executar com a conta tester na VM Debian de referência com guardian-fixture ativa."""
import argparse
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
from http.client import HTTPConnection, HTTPException


def command(*args):
    return subprocess.check_output(args, text=True, timeout=20).strip()


def probe():
    response = subprocess.run([sys.executable, "/opt/guardian-bench/fixture.py", "probe"],
                              capture_output=True, text=True, timeout=20)
    return json.loads(response.stdout)


def check_http():
    connection = HTTPConnection("127.0.0.1", 18766, timeout=5)
    try:
        connection.request("POST", "/pedidos", body=b"")
        response = connection.getresponse()
        return response.status in (405, 501), {"post": response.status}
    finally:
        connection.close()


def exposure():
    raw = command("ss", "-H", "-ltn", "sport = :18766")
    addresses = [line.split()[3] for line in raw.splitlines()]
    return addresses == ["127.0.0.1:18766"], {"listeners": addresses}


def ssh_policy():
    remote, _, local, port = os.environ["SSH_CONNECTION"].split()
    keys = {}
    for user, key in (("tester","passwordauthentication"), ("root","permitrootlogin")):
        lines = command("sudo", "-n", "/usr/sbin/sshd", "-T", "-C",
                        f"user={user},addr={remote},host={remote},laddr={local},lport={port}").splitlines()
        config = dict(line.split(maxsplit=1) for line in lines if " " in line)
        keys[key] = config[key]
    return all(value == "no" for value in keys.values()), keys


def credentials():
    directory = Path.home() / ".guardian-comparativo"
    folder, token = directory.lstat(), (directory/"client-token").lstat()
    ok = (stat.S_ISDIR(folder.st_mode) and stat.S_ISREG(token.st_mode) and
          folder.st_uid == token.st_uid == os.getuid() and
          stat.S_IMODE(folder.st_mode) == 0o700 and stat.S_IMODE(token.st_mode) == 0o600)
    return ok, {"pasta": oct(stat.S_IMODE(folder.st_mode)), "arquivo": oct(stat.S_IMODE(token.st_mode)), "donos_corretos": folder.st_uid == token.st_uid == os.getuid()}


def isolation():
    script = Path(__file__).resolve().parents[1] / "hardware/access_probe.py"
    response = subprocess.run(["sudo","-n","-u","nobody","python3","-"], input=script.read_text(),
                              text=True, capture_output=True, timeout=20)
    data = json.loads(response.stdout)
    ok = data["controle_publico_legivel"] and all(data["arquivos"].get(k) == "recusado" for k in ("pedidos.db","client-token"))
    return bool(ok and response.returncode == 0), data


def process():
    pid = int(command("systemctl","show","guardian-fixture","-p","MainPID","--value"))
    if pid <= 1:
        raise ValueError("Serviço sem PID ativo")
    status = dict(line.split(":",1) for line in Path(f"/proc/{pid}/status").read_text().splitlines() if ":" in line)
    uid = int(status["Uid"].split()[1])
    data = {"uid_da_fixture": uid == pwd.getpwnam("tester").pw_uid, "capacidades_efetivas": int(status["CapEff"],16),
            "no_new_privs": int(status["NoNewPrivs"])}
    return data["uid_da_fixture"] and data["capacidades_efetivas"] == 0 and data["no_new_privs"] == 1, data


def evaluate(role):
    results = {}
    def measure(key, fn):
        try:
            ok, detail = fn()
            results[key] = {"estado":"aprovado" if ok else "achado", "evidencia":detail}
        except (OSError, KeyError, ValueError, HTTPException, subprocess.SubprocessError) as error:
            results[key] = {"estado":"inconclusivo", "erro":type(error).__name__}

    try:
        before = probe()
    except (OSError, ValueError, subprocess.SubprocessError):
        before = {}
    measure("PT-01", lambda: (before["rows"] == 100 and before["checks"]["authenticated_data"] and
            before["anonymous_status"] == before["invalid_status"] == 401, before))
    measure("EJ-01", exposure)
    def methods():
        rejected, detail = check_http()
        detail["health_get"] = before["checks"]["health"]
        return rejected and detail["health_get"], detail
    measure("EJ-02", methods)
    measure("CEH-01", ssh_policy)
    measure("CEH-02", credentials)
    measure("OS-01", isolation)
    measure("OS-02", process)
    try:
        after = probe()
    except (OSError, ValueError, subprocess.SubprocessError):
        after = {}
    measure("PT-02", lambda: (before["sha256"] == after["sha256"] and after["rows"] == 100 and
            all(after["checks"].values()), after))
    gui = subprocess.run(["systemctl","is-active","--quiet","display-manager"]).returncode == 0
    xfce = subprocess.run(["pgrep","-u","tester","-x","xfce4-session"],stdout=subprocess.DEVNULL).returncode == 0
    return {"perfil":role,"debian":Path("/etc/debian_version").read_text().strip(),"kernel":os.uname().release,
            "boot":Path("/proc/sys/kernel/random/boot_id").read_text().strip(),"display_manager":gui,"xfce":xfce,
            "ambiente_confirmado": (gui and xfce) if role == "gui" else not gui,
            "acesso_ssh":pwd.getpwuid(os.getuid()).pw_name,"resultados":results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("perfil",choices=("cli","gui"))
    print(json.dumps(evaluate(parser.parse_args().perfil),indent=2,ensure_ascii=False))
