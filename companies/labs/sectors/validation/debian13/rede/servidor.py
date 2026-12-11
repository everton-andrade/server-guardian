"""Servidor da fixture. Registra apenas se o cabeçalho de teste estava presente."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import ssl


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with self.server.events.open('a') as stream:
            print(json.dumps({'cabecalho': bool(self.headers.get('Authorization'))}), file=stream)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('address')
    parser.add_argument('port', type=int)
    parser.add_argument('events', type=Path)
    parser.add_argument('--certificate')
    parser.add_argument('--key')
    args = parser.parse_args()
    class Server(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ':' in args.address else socket.AF_INET
    with Server((args.address, args.port), Handler) as server:
        server.events = args.events
        if args.certificate:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.certificate, args.key)
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
        server.serve_forever()
