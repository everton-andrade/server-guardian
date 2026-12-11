"""Acceptance of the fleet probes with two local HTTP fixtures and a test CA."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ssl
import subprocess
from threading import Thread
from urllib.error import URLError

import pytest

from fleet_service import probe


class Endpoint(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.paths.append(self.path)
        if self.path == '/redirect':
            self.send_response(302)
            self.send_header('Location', self.server.destination)
        else:
            self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


@contextmanager
def endpoint(tls=None):
    with ThreadingHTTPServer(('127.0.0.1', 0), Endpoint) as server:
        if tls:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        server.paths = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def test_fleet_tls_and_https_identity_and_transport(tmp_path, monkeypatch):
    cert, key = tmp_path/'ca.pem', tmp_path/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                    '-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost',
                    '-keyout',str(key),'-out',str(cert)],check=True,capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert,key)
    monkeypatch.setenv('no_proxy','*')
    with endpoint() as plain, endpoint(ctx) as secure:
        secure.destination = f'http://127.0.0.1:{plain.server_port}/final'
        def checks(host):
            return [dict(type='tls',target=host,port=secure.server_port),
                    dict(type='http',target=f'https://{host}:{secure.server_port}/')]
        for spec in checks('localhost'):
            with pytest.raises((URLError, ssl.SSLCertVerificationError)):
                probe(spec)
        monkeypatch.setenv('SSL_CERT_FILE',str(cert))
        monkeypatch.setattr('urllib.request._opener', None)
        for spec in checks('127.0.0.1'):
            with pytest.raises((URLError, ssl.SSLCertVerificationError)):
                probe(spec)
        assert not secure.paths
        assert all(probe(spec) for spec in checks('localhost'))
        with pytest.raises(URLError):
            probe(dict(type='http',target=f'https://localhost:{secure.server_port}/redirect'))
        assert not plain.paths
        secure.destination = f'https://localhost:{secure.server_port}/final'
        assert probe(dict(type='http', target=f'https://localhost:{secure.server_port}/redirect'))
        assert secure.paths[-1] == '/final'
