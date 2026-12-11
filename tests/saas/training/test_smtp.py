"""Actual local STARTTLS SMTP fixture; no third-party mail service involved."""
import json
import shutil
import socketserver
import ssl
import subprocess
from threading import Thread
import pytest
from argparse import Namespace
from tools.saas.training import Training
from tools.saas.training.mail import SMTPMail,BeforeSendError
from tools.saas.training.worker import run
from tools.saas.models import SaaSError


class SMTPHandler(socketserver.StreamRequestHandler):
    def reply(self,line):self.wfile.write(line+b'\r\n');self.wfile.flush()

    def handle(self):
        self.connection.settimeout(5);self.reply(b'220 localhost ESMTP lab')
        while True:
            line=self.rfile.readline(8192)
            if not line:return
            verb=line.split(b' ',1)[0].strip().upper()
            if verb in (b'EHLO',b'HELO'):
                self.reply(b'250-localhost');self.reply(b'250-STARTTLS');self.reply(b'250 AUTH PLAIN')
            elif verb==b'STARTTLS':
                self.reply(b'220 Ready for TLS')
                self.connection=self.server.tls.wrap_socket(self.connection,server_side=True)
                self.rfile=self.connection.makefile('rb');self.wfile=self.connection.makefile('wb')
            elif verb==b'AUTH':self.server.authenticated=True;self.reply(b'235 Authenticated')
            elif verb in (b'MAIL',b'RCPT',b'RSET'):self.reply(b'250 OK')
            elif verb==b'DATA':
                self.reply(b'354 Send data');body=bytearray()
                while True:
                    part=self.rfile.readline(8192)
                    if part==b'.\r\n':break
                    if not part or len(body)>64000:return
                    body.extend(part)
                self.server.messages.append(bytes(body));self.reply(b'250 Message accepted')
            elif verb==b'QUIT':self.reply(b'221 Bye');return
            else:self.reply(b'500 Unknown command')


@pytest.mark.parametrize("identity", ["trusted", "unknown_ca", "wrong_name"])
def test_real_starttls_authenticated_smtp_acceptance(app,tmp_path,monkeypatch,identity):
    if not shutil.which('openssl'):pytest.skip('Local TLS certificate generator unavailable')
    cert=tmp_path/'cert.pem';key=tmp_path/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
    with socketserver.TCPServer(('127.0.0.1',0),SMTPHandler) as server:
        server.tls=context;server.messages=[];server.authenticated=False
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            if identity == 'unknown_ca':
                monkeypatch.delenv('SSL_CERT_FILE', raising=False)
            else:
                monkeypatch.setenv('SSL_CERT_FILE',str(cert))
            path=tmp_path/'smtp.json';path.write_text(json.dumps(dict(host='127.0.0.1' if identity == 'wrong_name' else 'localhost',port=server.server_address[1],sender='training@company.test',username='lab',password='fixture-only-password',approved_recipients=['person@company.test'],authorization_reference='Synthetic lab only',domain_checks_reference='Local certificate; no external provider',enabled=True)));path.chmod(0o600)
            service,owner,_=app;org=service.create_organization(owner,'SMTP lab')['id'];training=Training(service)
            training.participant(owner,org,'Person','person@company.test','lab',True)
            plan=training.create(owner,org,'SMTP test','lab','https://training.company.test',delivery_mode='smtp');training.approve(owner,org,plan['campaign']['id'],plan['approval'])
            status = run(training,SMTPMail(path))['items'][0]['status']
            if identity != 'trusted':
                assert status == 'uncertain'
                assert not server.authenticated and not server.messages
                return
            assert status == 'accepted'
            assert len(server.messages)==1 and server.authenticated
            assert b'/exercise/' in server.messages[0]
            assert run(training,SMTPMail(path))['processed']==0
        finally:server.shutdown();thread.join(timeout=5)


def test_smtp_requires_private_enabled_exact_allowlist(tmp_path):
    path=tmp_path/'smtp.json';path.write_text('{}');path.chmod(0o644)
    with pytest.raises(SaaSError):SMTPMail(path)
    path.chmod(0o600)
    with pytest.raises(SaaSError):SMTPMail(path)


def test_configuration_preflight_does_not_claim_dns_or_delivery(app,tmp_path,monkeypatch):
    from tools.saas.training.cli import execute
    service,owner,_=app
    path=tmp_path/'smtp.json';secret='only-a-test-smtp-password'
    path.write_text(json.dumps(dict(host='smtp.company.test',port=587,sender='training@company.test',username='training',password=secret,approved_recipients=['person@company.test'],authorization_reference='lab approval',domain_checks_reference='manual review required',enabled=True)));path.chmod(0o600)
    monkeypatch.setattr('smtplib.SMTP',lambda *a,**k:pytest.fail('Configuration check must not connect'))
    result=execute(service,owner,Namespace(command='training-smtp-config-check',smtp_config=path))
    assert result['status']=='configuration_declared_not_verified' and result['network_attempted'] is False
    assert result['dns_verified'] is False and result['delivery_verified'] is False and secret not in json.dumps(result)
