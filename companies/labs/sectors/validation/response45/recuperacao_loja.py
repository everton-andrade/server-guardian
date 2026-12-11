"""Ensaio local de recuperação de pedidos fictícios. Usa somente uma pasta temporária."""
import hashlib
import json
import shutil
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError
from urllib.request import urlopen


def verify_files(folder, manifest):
    return {
        name for name, digest in manifest.items()
        if (folder / name).is_file() and hashlib.sha256((folder / name).read_bytes()).digest() == digest
    }


@contextmanager
def orders_api(folder):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/pedidos":
                self.send_error(404)
                return
            try:
                orders = [json.loads(p.read_bytes()) for p in sorted(folder.glob("*.json"))]
            except (ValueError, OSError):
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(orders).encode())

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/pedidos"
        finally:
            server.shutdown()
            thread.join()


def probe(url, expected):
    try:
        with urlopen(url, timeout=5) as response:
            orders = json.load(response)
            return {"http": response.status, "pedidos": len(orders), "integra": orders == expected}
    except HTTPError as exc:
        with exc:
            return {"http": exc.code, "pedidos": None, "integra": False}


def recover(live, backup, manifest, authorized, online):
    if not authorized or not online:
        return "aguardando intervenção", 0
    damaged = manifest.keys() - verify_files(live, manifest)
    if not damaged:
        return "já restaurado", 0
    if verify_files(backup, manifest) != manifest.keys():
        return "backup inválido", 0
    for name in sorted(damaged):
        staged = live / "restaurando.tmp"
        shutil.copyfile(backup / name, staged)
        staged.replace(live / name)
    return "aguardando verificação", len(damaged)


def trial(label, amount, *, authorized=True, online=True, invalid=False, lost_ack=False):
    expected = [{"id": i, "centavos": i * 7} for i in range(1, 101)]
    with tempfile.TemporaryDirectory() as scratch:
        live = Path(scratch) / "loja"
        live.mkdir()
        for order in expected:
            (live / f"{order['id']:03}.json").write_text(json.dumps(order))
        backup = Path(scratch) / "backup"
        shutil.copytree(live, backup)
        manifest = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in backup.iterdir()}
        with orders_api(live) as url:
            baseline = probe(url, expected)
            for name in sorted(manifest)[:amount]:
                (live / name).write_text("fixture indisponível")
            start = monotonic()
            before = probe(url, expected)
            if invalid:
                (backup / "099.json").write_text("cópia fictícia inválida")
            state, writes = recover(live, backup, manifest, authorized, online)
            if lost_ack:
                state, retry_writes = recover(live, backup, manifest, authorized, online)
            else:
                retry_writes = None
            after = probe(url, expected)
            valid = verify_files(live, manifest)
            should_restore = authorized and online and not invalid
            ok = (baseline["integra"] and before["http"] == 503
                  and after["integra"] == should_restore
                  and writes == (amount if should_restore else 0)
                  and len(valid) == (100 if should_restore else 100 - amount)
                  and (not lost_ack or retry_writes == 0))
            return dict(cenario=label, afetados=amount, api_inicial=baseline, api_apos_falha=before,
                        api_final=after, arquivos_integros=len(valid), decisao=state,
                        escritas=writes, escritas_na_retentativa=retry_writes,
                        ms_ate_conferencia=round((monotonic()-start)*1000), esperado_confirmado=ok)


def execute():
    return [trial("Sem recuperação autorizada", 25, authorized=False),
            trial("Recuperação individual", 1), trial("Recuperação de lote", 25),
            trial("Backup inconsistente", 25, invalid=True),
            trial("Agent indisponível (simulado)", 25, online=False),
            trial("Confirmação perdida após a escrita (simulada)", 25, lost_ack=True)]


if __name__ == "__main__":
    results = execute()
    print(json.dumps(results, ensure_ascii=False, indent=2))
    raise SystemExit(not all(r["esperado_confirmado"] for r in results))
