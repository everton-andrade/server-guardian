from http.server import BaseHTTPRequestHandler, HTTPServer
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).with_suffix(".sqlite"))
db.execute("CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, message TEXT NOT NULL)")
db.execute("INSERT OR IGNORE INTO records VALUES (1, 'guardian-test')")
db.commit()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/records/1":
            self.send_error(404)
            return
        value = db.execute("SELECT message FROM records WHERE id=1").fetchone()[0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(value.encode())

HTTPServer(("127.0.0.1", 18764), Handler).serve_forever()
