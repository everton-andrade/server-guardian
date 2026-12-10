"""Deterministic educational mail and bounded adapters; default never sends externally."""
from email.message import EmailMessage
from email.utils import formatdate
import hashlib
import json
import os
from pathlib import Path
import smtplib
import ssl
import stat
import tempfile
from ..storage import private_file,outside_code
from . import validation as v

TEMPLATES={
    'document':dict(subject='Uma orientação da equipe está disponível',body='Há uma orientação para revisão da sua equipe. Abra o portal para conferir. Não envie senhas ou códigos por e-mail.'),
    'response':dict(subject='Uma solicitação de triagem está disponível',body='Uma solicitação de triagem aguarda sua avaliação no portal da equipe. Use o procedimento de confirmação conhecido. Não execute comandos nem envie credenciais.'),
}
for template in TEMPLATES.values():
    template['footer']='Se desconfiar da mensagem, use o canal de segurança já conhecido da empresa. Não use um link desta mensagem para procurar um canal de denúncia.'


def message(job,sender):
    template=json.loads(job['template']);url=job['base_url']+'/exercise/'+job['token_secret']
    mail=EmailMessage()
    mail['From']=v.email(sender);mail['To']=v.email(job['email'])
    mail['Subject']=template['subject']
    mail['Message-ID']='<'+job['id']+'@training.server-guardian.invalid>'
    mail['Date']=formatdate(job['due'],usegmt=True)
    mail.set_content(template['body']+'\n\nPortal: '+url+'\n\n'+template['footer']+'\n')
    return mail.as_bytes()


def private_directory(path):
    path=Path(path).absolute();outside_code(path)
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
        raise v.invalid('Use diretório privado 0700 sem symlink para mensagens.')
    return path


class BeforeSendError(Exception):
    """Known failure before submission; a bounded retry is safe."""


class LocalMail:
    kind='local'
    sender='treinamento@server-guardian.test'
    def __init__(self,state):self.directory=private_directory(Path(state)/'training-mail')

    def deliver(self,job):
        if not job['email'].rsplit('@',1)[1].endswith(('.test','.invalid')):
            raise BeforeSendError('local_requires_reserved_domain')
        body=message(job,self.sender);path=self.directory/(job['id']+'.eml')
        if path.exists() or path.is_symlink():
            private_file(path)
            if hashlib.sha256(path.read_bytes()).digest()!=hashlib.sha256(body).digest():
                raise RuntimeError('local_message_changed')
            return 'local_capture'
        fd,temporary=tempfile.mkstemp(prefix='.message-'+job['id']+'-',dir=self.directory)
        try:
            with os.fdopen(fd,'wb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path)
            directory=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return 'local_capture'


class SMTPMail:
    kind='smtp'
    def __init__(self,path):
        path=Path(path).absolute();outside_code(path);private_file(path)
        if path.stat().st_size>32000:raise v.invalid('Configuração SMTP acima do limite.')
        data=json.loads(path.read_text())
        expected={'host','port','sender','username','password','approved_recipients','authorization_reference','domain_checks_reference','enabled'}
        if set(data)!=expected or data['enabled'] is not True:raise v.invalid('SMTP exige habilitação e autorização específicas.')
        self.sender=v.email(data['sender']);self.host=v.text(data['host'],253)
        if not all(c.isascii() and (c.isalnum() or c in '.-') for c in self.host):raise v.invalid()
        self.port=v.integer(data['port'],1,65535)
        if not isinstance(data['approved_recipients'],list) or not 1<=len(data['approved_recipients'])<=1000:raise v.invalid()
        self.allowed={v.email(value) for value in data['approved_recipients']}
        self.username=v.text(data['username'],254)
        v.text(data['password'],1024);self.password=data['password']
        v.text(data['authorization_reference'],240);v.text(data['domain_checks_reference'],240)
        self.config=data

    def deliver(self,job):
        if job['email'] not in self.allowed:raise BeforeSendError('recipient_not_approved')
        if not job['base_url'].startswith('https://'):raise BeforeSendError('public_https_required')
        body=message(job,self.sender)
        # From this point, unexpected network failures are uncertain, never auto-retried.
        with smtplib.SMTP(self.host,self.port,timeout=10) as smtp:
            smtp.ehlo();smtp.starttls(context=ssl.create_default_context());smtp.ehlo()
            smtp.login(self.username,self.password)
            refused=smtp.sendmail(self.sender,[job['email']],body)
            if refused:raise BeforeSendError('recipient_refused')
        return 'smtp_accepted_not_delivery_confirmation'
