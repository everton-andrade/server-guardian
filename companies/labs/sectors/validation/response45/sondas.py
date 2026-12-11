"""Estímulos locais em diretório temporário. A observação é do Labs."""

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from time import monotonic


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute():
    results = {}

    def check(number, action):
        start = monotonic()
        try:
            value = action()
            if not value:
                raise ValueError("oráculo não confirmou o estímulo")
            results[str(number)] = dict(status="observado", observacao=value)
        except Exception as error:
            results[str(number)] = dict(status="falha", erro=str(error))
        results[str(number)]["ms"] = round(1000 * (monotonic() - start))

    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        docs = root / "pedidos"
        docs.mkdir()
        for i in range(20):
            (docs / f"{i}.json").write_text(json.dumps({"pedido": i}))
        original = {p.name: digest(p) for p in docs.iterdir()}
        backup = shutil.copytree(docs, root / "backup")

        def rename():
            for p in docs.glob("*.json"):
                p.rename(p.with_suffix(".simulado"))
            return len(list(docs.glob("*.simulado"))) == len(original)

        def invalid():
            for p in docs.iterdir():
                p.write_bytes(b"\xffLAB")
            return all(digest(p) != original[p.stem + ".json"] for p in docs.iterdir())

        def restore():
            restored = shutil.copytree(backup, root / "restaurado")
            return {p.name: digest(p) for p in restored.iterdir()} == original

        def text_change(filename, before, after):
            file = root / filename
            file.write_text(before)
            initial = digest(file)
            file.write_text(after)
            return initial != digest(file)

        def permissions():
            file = root / "privado"
            file.touch(mode=0o600)
            file.chmod(0o640)
            return file.stat().st_mode & 0o777 == 0o640

        def missing():
            file = root / "obrigatorio"
            file.touch()
            file.unlink()
            return not file.exists()

        check(1, rename)
        check(2, invalid)
        check(3, lambda: text_change("NOTA-LAB.txt", "", "Exercício de recuperação"))
        check(4, restore)
        check(5, lambda: text_change("app.conf", "normal", "alterado"))
        check(6, lambda: text_change("executavel-de-teste", "versao A", "versao B"))
        check(7, permissions)
        check(8, missing)

        def certificate(hostname, trusted):
            crt = root / "local.crt"
            if not crt.exists():
                subprocess.run(
                    [
                        "openssl",
                        "req",
                        "-x509",
                        "-newkey",
                        "rsa:2048",
                        "-nodes",
                        "-days",
                        "1",
                        "-subj",
                        "/CN=guardian.test",
                        "-addext",
                        "subjectAltName=DNS:guardian.test",
                        "-keyout",
                        str(root / "teste.key"),
                        "-out",
                        str(crt),
                    ],
                    check=True,
                    capture_output=True,
                )

            def verify(host, trust):
                cmd = ["openssl", "verify", "-verify_hostname", host]
                if trust:
                    cmd.extend(["-CAfile", str(crt)])
                return subprocess.run(cmd + [str(crt)], capture_output=True)

            good = verify("guardian.test", True)
            bad = verify(hostname, trusted)
            reason = b"hostname mismatch" if trusted else b"self-signed certificate"
            return good.returncode == 0 and bad.returncode != 0 and reason in bad.stderr

        check(13, lambda: certificate("guardian.test", False))
        check(14, lambda: certificate("outro.test", True))
        check(
            15,
            lambda: text_change("resolvedor-ficticio.json", "192.0.2.1", "192.0.2.2"),
        )
        # Estes inventários são dados inertes, jamais unidades ou tarefas instaladas.
        for number, filename in [
            (25, "servicos"),
            (26, "agendamentos"),
            (27, "autostart"),
        ]:
            check(number, lambda f=filename: text_change(f, "[]", '["guardian-demo"]'))
        check(32, lambda: backup_access(root))
    return dict(
        boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        os=Path("/etc/os-release").read_text().splitlines()[0],
        resultados=results,
    )


def backup_access(root):
    p = root / "backup-simulado"
    p.write_text("sintetico")
    p.chmod(0o604)
    return bool(p.stat().st_mode & 0o004)


if __name__ == "__main__":
    report = execute()
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit(
        any(row["status"] != "observado" for row in report["resultados"].values())
    )
