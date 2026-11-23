"""Local users, expiring sessions and an operator audit journal."""
import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import stat
import time
from pathlib import Path

ROLES = ("reader", "operator")


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)


class Auth:
    def __init__(self, path, ttl=1800, clock=time.time):
        self.path, self.ttl, self.clock = Path(path), ttl, clock
        if not 1 <= ttl <= 86400:
            raise ValueError("Duração de sessão inválida")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.path.parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Use um diretório privado do operador para autenticação")
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
        info = self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise ValueError("Arquivo de autenticação inseguro")
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, role TEXT NOT NULL, salt BLOB NOT NULL, password BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, name TEXT NOT NULL, csrf TEXT NOT NULL, expires REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS failures (name TEXT PRIMARY KEY, attempts INTEGER NOT NULL, retry REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY, time REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, result TEXT NOT NULL)")

    def connect(self):
        return closing_connection(self.path)

    def add_user(self, name, role, password):
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", name) or role not in ROLES or len(password) < 12:
            raise ValueError("Use um nome válido, reader ou operator, e senha com ao menos 12 caracteres")
        salt = secrets.token_bytes(16)
        hashed = password_hash(password, salt)
        with self.connect() as db:
            db.execute("INSERT INTO users VALUES (?,?,?,?)", (name, role, salt, hashed))
            db.execute("INSERT INTO audit(time,actor,action,target,result) VALUES (?,?,?,?,?)",
                       (self.clock(), "local-admin", "create_user", name, role))

    def event(self, actor, action, target, result):
        with self.connect() as db:
            db.execute("INSERT INTO audit(time,actor,action,target,result) VALUES (?,?,?,?,?)",
                       (self.clock(), actor, action, target, result))

    def login(self, name, password):
        now = self.clock()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            failure = db.execute("SELECT attempts,retry FROM failures WHERE name=?", (name,)).fetchone()
            if failure and failure[1] > now:
                return None
            row = db.execute("SELECT salt,password FROM users WHERE name=?", (name,)).fetchone()
            salt, expected = row if row else (b"0" * 16, b"0" * 32)
            valid = hmac.compare_digest(password_hash(password, salt), expected) and row is not None
            if not valid:
                attempts = (failure[0] if failure and failure[1] > now - 300 else 0) + 1
                db.execute("INSERT OR REPLACE INTO failures VALUES (?,?,?)",
                           (name, attempts, now + (300 if attempts >= 5 else 0)))
                db.execute("INSERT INTO audit(time,actor,action,target,result) VALUES (?,?,?,?,?)",
                           (now, name[:64], "login", "", "denied"))
                return None
            db.execute("DELETE FROM failures WHERE name=?", (name,))
            db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            db.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                       (hashlib.sha256(token.encode()).hexdigest(), name, csrf, now + self.ttl))
            db.execute("INSERT INTO audit(time,actor,action,target,result) VALUES (?,?,?,?,?)",
                       (now, name, "login", "", "success"))
            return token

    def session(self, token):
        if not token or len(token) > 128:
            return None
        with self.connect() as db:
            row = db.execute("""SELECT u.name,u.role,s.csrf FROM sessions s JOIN users u
                ON u.name=s.name WHERE s.hash=? AND s.expires>?""",
                (hashlib.sha256(token.encode()).hexdigest(), self.clock())).fetchone()
        return dict(name=row[0], role=row[1], csrf=row[2]) if row else None

    def logout(self, token):
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE hash=?", (hashlib.sha256(token.encode()).hexdigest(),))


class closing_connection:
    """Commit or roll back, then close the SQLite connection."""
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15)

    def __enter__(self):
        return self.db

    def __exit__(self, *exc):
        try:
            return self.db.__exit__(*exc)
        finally:
            self.db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add-user")
    add.add_argument("name")
    add.add_argument("--role", choices=ROLES, required=True)
    sub.add_parser("events")
    args = parser.parse_args()
    auth = Auth(args.database)
    if args.command == "events":
        with auth.connect() as db:
            for row in db.execute("SELECT time,actor,action,target,result FROM audit ORDER BY seq"):
                print(*row, sep="\t")
        return
    password = getpass.getpass("Senha: ")
    if password != getpass.getpass("Repita a senha: "):
        parser.error("As senhas diferem")
    auth.add_user(args.name, args.role, password)
    print("Usuário cadastrado.")


if __name__ == "__main__":
    main()
