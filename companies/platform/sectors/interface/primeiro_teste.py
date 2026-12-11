"""Assistente de uma máquina. O broker instalado permanece responsável pelas operações."""
import argparse
import fcntl
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[4]
STATE = Path.home() / ".local/state/server-guardian/primeiro-teste"
BASE = Path("/opt/server-guardian-hardlinks")
CONTROL = "SG-03-KPTR"


def run(*args, capture=False):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE if capture else None,
                          text=True).stdout


def write(path, text):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        f.write(text)
    os.replace(f.name, path)


def review(text):
    print(text)
    return input("Digite SIM para autorizar ou Enter para voltar: ").strip() == "SIM"


def receipt(action, tx, plan, name, before=None):
    cli = BASE / "sg-controls"
    pin = STATE / "servidor.json"
    controller = STATE / "controller"
    args = [cli, "run", action, CONTROL, tx, "--state", controller, "--pin", pin, "--plan-hash", plan]
    if before is not None:
        args.extend(["--expected", str(before)])
    if action != "status":
        args.append("--confirm")
    raw = run(*args, capture=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=STATE) as f:
        f.write(raw)
        f.flush()
        run(cli, "verify", f.name, "--pin", pin, "--controller", controller / "identity.json", capture=True)
    write(STATE / name, raw)
    return json.loads(raw)["result"]


def cycle():
    if os.geteuid() == 0:
        raise ValueError("Abra o assistente com sua conta normal para preservar a identidade.")
    distro = platform.freedesktop_os_release()
    if (distro.get("ID"), distro.get("VERSION_ID")) != ("debian", "13"):
        raise ValueError("Este primeiro ciclo foi preparado para Debian 13.")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.resolve() != STATE or STATE.stat().st_uid != os.getuid() or STATE.stat().st_mode & 0o077:
        raise ValueError(f"Confira a permissão e o proprietário da pasta privada {STATE}.")
    with (STATE / "assistente.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        transaction()



def transaction():
    cli = BASE / "sg-controls"
    if not cli.is_file():
        if not review("Instalar o componente local e, se necessária, a dependência python3-cryptography?"):
            return
        if subprocess.run(["/usr/bin/python3", "-I", "-c", "import cryptography"], capture_output=True).returncode:
            run("sudo", "apt-get", "update")
            run("sudo", "apt-get", "install", "python3-cryptography")
        run(sys.executable, ROOT / "guardian-setup.py", "install", "--confirm")
    pin = STATE / "servidor.json"
    identity = STATE / "controller/identity.json"
    if not pin.exists():
        if not review("Vincular o componente local à identidade de teste desta conta?"):
            return
        if not identity.exists():
            run(BASE / "sg-hardlinks", "init", identity.parent)
        write(pin, run("sudo", cli, "enroll", identity, capture=True))
    if not identity.is_file():
        raise ValueError("Identidade original ausente. Recupere a identidade antes de continuar.")
    txfile = STATE / "transacao.txt"
    if not txfile.exists():
        write(txfile, str(uuid4()))
    tx = str(UUID(txfile.read_text().strip()))
    run("sudo", "-v")
    initial = STATE / "antes.json"
    if not initial.exists():
        receipt("status", tx, "0"*64, initial.name)
    run(cli, "verify", initial, "--pin", pin, "--controller", identity, capture=True)
    original = json.loads(initial.read_text())
    if original["request"]["execution_id"] != tx or original["control"]["control_id"] != CONTROL or original["request"]["operation"] != "status":
        raise ValueError("O recibo inicial não corresponde à transação desta máquina.")
    before = original["result"]["value_after"]
    if type(before) is not int:
        raise ValueError("Leitura inicial inconclusiva.")
    if before == 2:
        print("Já protegido. A leitura assinada está em", initial)
        return
    planfile = STATE / "revisao.txt"
    if not planfile.exists():
        write(planfile, f"{CONTROL}: restringir a exposição de endereços do kernel de {before} para 2. Pode limitar depuração e profiling. O ajuste persiste após reiniciar.\n")
    plan = hashlib.sha256(planfile.read_bytes()).hexdigest()
    hashfile = STATE / "revisao.sha256"
    if hashfile.exists() and hashfile.read_text().strip() != plan:
        raise ValueError("A revisão mudou. Preserve os recibos e confira o plano original.")
    write(hashfile, plan)
    result = receipt("status", tx, plan, "consulta.json", before)
    phase = result["phase"]
    persistence = result["persistence"]
    print(f"Valor atual: {result['value_after']}. Valor original: {before}.")
    if persistence.get("conflicts"):
        raise ValueError("O broker encontrou divergências. Consulte o recibo consulta.json.")
    if phase == "unknown" and result["value_after"] == before:
        print(f"Controle {CONTROL}. Valor observado {before}, valor proposto 2.")
        if review(planfile.read_text()):
            result = receipt("apply", tx, plan, "aplicar.json", before)
            if result["phase"] != "applied" or result["value_after"] != 2:
                raise ValueError("Aplicação inconclusiva. Confira o recibo.")
            print("Aplicado. Salve seu trabalho, reinicie quando puder e abra este assistente novamente.")
    elif phase == "applied":
        print("Persistência confirmada após reboot." if persistence.get("verified_after_reboot")
              else "Persistência pendente. Reinicie quando puder e volte a este menu.")
        if review("Restaurar a configuração anterior com o backup desta transação?"):
            result = receipt("rollback", tx, plan, "rollback.json", before)
            print("Estado da recuperação:", result["phase"], "· Reinicie e volte para conferir.")
    elif phase == "restored" and persistence.get("restoration_verified_after_reboot") and result["value_after"] == before:
        print("Restauração confirmada após reboot. Ciclo concluído.")
    elif phase == "restoring":
        print("Restauração em andamento. Reinicie e volte para conferir.")
    else:
        raise ValueError(f"Estado {phase}. Preserve os recibos e revise antes de prosseguir.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnostico", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.diagnostico:
        run(sys.executable, ROOT / "guardian.py")
        return
    while True:
        print("\nServer Guardian · Debian 13\n1  Conferir meu computador (somente leitura)\n2  Iniciar ou retomar um ajuste de segurança\n3  Identificar portas e alertas USB (somente leitura)\n0  Sair")
        choice = input("Escolha: ").strip()
        if choice == "0":
            return
        try:
            if choice == "1":
                run(sys.executable, ROOT / "guardian.py")
            elif choice == "2":
                print("Os recibos ficam em", STATE)
                cycle()
            elif choice == "3":
                run(sys.executable, Path(__file__).with_name("usb_status.py"))
            else:
                print("Escolha 1, 2, 3 ou 0.")
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            print("Etapa interrompida.", exc, file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nAssistente encerrado.")
