"""Simulador sem rede externa. Única operação: restaurar um valor fictício em SQLite."""

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from time import monotonic


class Bancada:
    def __init__(self, root):
        self.path = root / "laboratorio.sqlite"
        with closing(self.connect()) as db, db:
            db.executescript(
                """
            CREATE TABLE IF NOT EXISTS estacoes(
                cliente TEXT, pc TEXT, config TEXT DEFAULT 'original', online INTEGER DEFAULT 1,
                autorizada INTEGER DEFAULT 1, incompativel INTEGER DEFAULT 0,
                PRIMARY KEY(cliente,pc));
            CREATE TABLE IF NOT EXISTS ordens(
                id INTEGER PRIMARY KEY, cliente TEXT, pc TEXT, prazo INTEGER, estado TEXT,
                motivo TEXT, anterior TEXT, UNIQUE(cliente,pc));
            CREATE TABLE IF NOT EXISTS aplicadas(id INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS pedidos(id INTEGER PRIMARY KEY, valor INTEGER);
            """
            )
            if not db.execute("SELECT 1 FROM estacoes").fetchone():
                db.executemany(
                    "INSERT INTO estacoes(cliente,pc) VALUES (?,?)",
                    [(c, p) for c in ("A", "B") for p in ("pc1", "pc2", "pc3")],
                )
                db.executemany(
                    "INSERT INTO pedidos VALUES (?,?)", [(i, i * 7) for i in range(100)]
                )

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def change(self, cliente="A", pc="pc1", **changes):
        allowed = {"config", "online", "autorizada", "incompativel"}
        if not changes or not changes.keys() <= allowed:
            raise ValueError("fixture inválida")
        sql = ",".join(key + "=?" for key in changes)
        with closing(self.connect()) as db, db:
            db.execute(
                "UPDATE estacoes SET " + sql + " WHERE cliente=? AND pc=?",
                (*changes.values(), cliente, pc),
            )

    def detect(self, cliente="A", pc="pc1", human=False):
        with closing(self.connect()) as db, db:
            row = db.execute(
                "SELECT * FROM estacoes WHERE cliente=? AND pc=?", (cliente, pc)
            ).fetchone()
            if row["config"] == "original":
                return None
            db.execute(
                "INSERT OR IGNORE INTO ordens(cliente,pc,prazo,estado,anterior) VALUES (?,?,10,?,?)",
                (cliente, pc, "aguarda" if human else "pronta", row["config"]),
            )
            return db.execute(
                "SELECT id FROM ordens WHERE cliente=? AND pc=?", (cliente, pc)
            ).fetchone()[0]

    def decide(self, cliente, order, approve, now=1):
        with closing(self.connect()) as db, db:
            updated = db.execute(
                """UPDATE ordens SET estado=? WHERE id=? AND cliente=?
                                    AND estado='aguarda' AND prazo>?""",
                ("pronta" if approve else "recusada", order, cliente, now),
            )
            return updated.rowcount == 1

    def run(self, cliente, order, now=2, lost_ack=False):
        with closing(self.connect()) as db, db:
            row = db.execute(
                """SELECT o.*,e.online,e.autorizada FROM ordens o
                JOIN estacoes e USING(cliente,pc) WHERE o.id=? AND o.cliente=?""",
                (order, cliente),
            ).fetchone()
            if not row:
                return "fora_do_escopo"
            if row["estado"] != "pronta":
                return row["estado"]
            if now >= row["prazo"] or not row["autorizada"]:
                db.execute("UPDATE ordens SET estado='bloqueada' WHERE id=?", (order,))
                return "bloqueada"
            if not row["online"]:
                return "pendente"
            pc = row["pc"]
            if db.execute(
                "INSERT OR IGNORE INTO aplicadas VALUES (?)", (order,)
            ).rowcount:
                db.execute(
                    "UPDATE estacoes SET config='original' WHERE cliente=? AND pc=?",
                    (cliente, pc),
                )
        # O ACK pode sumir depois do commit da operação.
        if lost_ack:
            return "incerta"
        with closing(self.connect()) as db, db:
            state = self.audit(cliente, pc)
            ok = state == ("original", 1, 100, 34650)
            if not ok:
                db.execute(
                    "UPDATE estacoes SET config=? WHERE cliente=? AND pc=?",
                    (row["anterior"], cliente, pc),
                )
            status = "verificada" if ok else "revertida_requer_operador"
            db.execute("UPDATE ordens SET estado=? WHERE id=?", (status, order))
            return status

    def audit(self, cliente="A", pc="pc1"):
        with closing(self.connect()) as db:
            machine = db.execute(
                "SELECT config, CASE WHEN incompativel AND config='original' THEN 0 ELSE 1 END FROM estacoes WHERE cliente=? AND pc=?",
                (cliente, pc),
            ).fetchone()
            orders = db.execute("SELECT count(*),sum(valor) FROM pedidos").fetchone()
            return (*machine, *orders)

    def count(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT count(*) FROM aplicadas").fetchone()[0]


def exercise(n, root):
    lab = Bancada(root)
    if n == 2:
        for i in range(20):
            (root / f"legitimo-{i}").write_text("versão aprovada")
        return lab.detect() is None and lab.count() == 0
    lab.change(config="desvio")
    order = lab.detect(human=n == 3)
    if n == 1:
        return lab.run("A", order) == "verificada" and lab.audit() == (
            "original",
            1,
            100,
            34650,
        )
    if n == 3:
        for pc in ("pc2", "pc3"):
            lab.change(pc=pc, config="desvio")
        denied, expired = (lab.detect(pc=pc, human=True) for pc in ("pc2", "pc3"))
        return all(
            (
                lab.run("A", order) == "aguarda",
                lab.decide("A", denied, False),
                lab.run("A", denied) == "recusada",
                not lab.decide("A", expired, True, now=11),
                lab.decide("A", order, True),
                lab.run("A", order) == "verificada",
                lab.count() == 1,
            )
        )
    if n == 4:
        lab.change("B", config="outro-cliente")
        return (
            lab.run("B", order) == "fora_do_escopo"
            and lab.run("A", order) == "verificada"
            and lab.audit("B")[0] == "outro-cliente"
        )
    if n == 5:
        return (
            lab.run("A", order, lost_ack=True) == "incerta"
            and lab.audit()[0] == "original"
            and Bancada(root).run("A", order) == "verificada"
            and lab.count() == 1
        )
    if n == 6:
        lab.change(online=0)
        pending = lab.run("A", order)
        lab.change(autorizada=0, online=1)
        return (
            pending == "pendente"
            and lab.run("A", order) == "bloqueada"
            and lab.count() == 0
        )
    if n == 7:
        lab.change(incompativel=1)
        return lab.run("A", order) == "revertida_requer_operador" and lab.audit() == (
            "desvio",
            1,
            100,
            34650,
        )
    if n == 8:
        lab.change(incompativel=1)
        for pc in ("pc2", "pc3"):
            lab.change(pc=pc, config="desvio")
        attempted = []
        for pc in ("pc1", "pc2", "pc3"):
            attempted.append(pc)
            if lab.run("A", lab.detect(pc=pc)) != "verificada":
                break
        return (
            attempted == ["pc1"]
            and lab.count() == 1
            and all(lab.audit(pc=p)[0] == "desvio" for p in ("pc2", "pc3"))
        )
    if n == 9:
        reopened = Bancada(root)
        return (
            reopened.detect() == order
            and reopened.run("A", order) == "verificada"
            and lab.count() == 1
        )
    raise ValueError(n)


def execute():
    rows = {}
    for n in range(1, 10):
        start = monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                ok = exercise(n, Path(tmp))
                rows["R" + str(n)] = {"simulacao": bool(ok)}
            except Exception as exc:
                rows["R" + str(n)] = {"simulacao": False, "erro": str(exc)}
        rows["R" + str(n)]["ms"] = round(1000 * (monotonic() - start))
    return rows


if __name__ == "__main__":
    rows = execute()
    print(json.dumps(rows))
    raise SystemExit(not all(v["simulacao"] for v in rows.values()))
