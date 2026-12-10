"""Loopback-only training portal; production HTTPS deployment is a separate gate."""
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import hmac
import json
import secrets
from threading import BoundedSemaphore
from urllib.parse import parse_qs,urlsplit
from ..models import SaaSError,denied
from . import reports,validation as v,web_views as views
from .exercises import Exercises
from .worker import run


class TrainingServer(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=16
    allow_reuse_address=False
    def __init__(self,training,organization,port,public_origin=None):
        self.training=training;self.organization=organization;self.slots=BoundedSemaphore(16)
        self.public_origin=public_origin
        super().__init__(('127.0.0.1',port),Handler)

    def get_request(self):
        sock,address=super().get_request();sock.settimeout(5);return sock,address

    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):self.shutdown_request(request);return
        try:super().process_request(request,address)
        except BaseException:self.slots.release();raise

    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()

    def handle_error(self,request,address):pass  # No request paths, passwords or capability URLs in logs.


class Handler(BaseHTTPRequestHandler):
    server_version='GuardianTraining'
    sys_version=''

    def log_message(self,*args):pass

    @property
    def training(self):return self.server.training

    def reply(self,body,status=200,cookies=(),content_type='text/html; charset=utf-8'):
        raw=body.encode('utf-8');self.send_response(status)
        for name,value in [('Content-Type',content_type),('Content-Length',str(len(raw))),('Cache-Control','no-store'),('Referrer-Policy','strict-origin'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")]:self.send_header(name,value)
        for cookie in cookies:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(raw)

    def cookie(self,name):
        cookies=SimpleCookie()
        try:cookies.load(self.headers.get('Cookie',''))
        except Exception:return ''
        return cookies[name].value if name in cookies else ''

    @staticmethod
    def set_cookie(name,value,clear=False):return name+'='+value+'; HttpOnly; SameSite=Strict; Path=/'+('; Max-Age=0' if clear else '')

    def route(self):
        host=self.headers.get('Host','')
        self.is_public=bool(self.server.public_origin and host==urlsplit(self.server.public_origin).netloc)
        if not self.is_public and host not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)):raise denied()
        self.origin=self.server.public_origin if self.is_public else 'http://'+host
        url=urlsplit(self.path)
        if url.scheme or url.netloc or len(self.path)>2048:raise denied()
        if self.is_public and not url.path.startswith('/exercise/'):raise denied()
        return url.path,parse_qs(url.query,max_num_fields=10)

    def exercises(self):return Exercises(self.training,self.server.organization,self.origin if self.is_public else None)

    def fields(self):
        if self.headers.get('Origin')!=self.origin:raise denied()
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:raise denied()
        if self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded':raise denied()
        length=self.headers.get('Content-Length','')
        if not length.isdigit() or not 0<int(length)<=16000:raise denied()
        fields=parse_qs(self.rfile.read(int(length)).decode('utf-8'),keep_blank_values=True,max_num_fields=16,strict_parsing=True)
        if any(len(value)!=1 for value in fields.values()):raise denied()
        return {name:value[0] for name,value in fields.items()}

    def csrf(self,fields):
        value=self.cookie('sgtraining_csrf')
        if len(value)!=43 or not hmac.compare_digest(value,fields.get('csrf','')):raise denied()

    def principal(self):
        token=self.cookie('sgtraining_session')
        with self.training.scope(token,self.server.organization,'web') as (_,actor):return token,actor

    def do_GET(self):
        try:self.get()
        except (SaaSError,ValueError,UnicodeError):self.reply(views.page('Acesso indisponível','<p>Confira o login, a autorização ou a validade do exercício.</p>'),404)
        except Exception:self.reply(views.page('Não foi possível concluir','<p>Preserve o estado e tente novamente.</p>'),500)

    def get(self):
        path,query=self.route();csrf=secrets.token_urlsafe(32)
        if path.startswith('/exercise/'):
            capability=path.removeprefix('/exercise/');page=self.exercises().visit(capability)
            self.reply(views.exercise(capability,page['nonce']));return
        cookie=self.set_cookie('sgtraining_csrf',csrf)
        if path=='/login':self.reply(views.login(csrf),cookies=[cookie]);return
        try:token,actor=self.principal()
        except SaaSError:self.reply(views.login(csrf),401,[cookie]);return
        admin=actor.role in ('admin','platform_admin');org=self.server.organization
        if path=='/mailbox':self.reply(views.mailbox(reports.local_mailbox(self.training,token,org),csrf),cookies=[cookie]);return
        if path=='/':self.reply(views.dashboard(reports.listing(self.training,token,org),csrf,admin),cookies=[cookie]);return
        if path in ('/campaign','/report.json'):
            identifier=query.get('id',[''])[0];document=reports.report(self.training,token,org,identifier)
            if path=='/report.json':self.reply(json.dumps(document,ensure_ascii=False),content_type='application/json');return
            plan=self.training.preview(token,org,identifier) if admin else None
            pending=reports.pending(self.training,token,org,identifier) if actor.role!='reader' else []
            self.reply(views.campaign(document,plan,csrf,admin,pending),cookies=[cookie]);return
        raise denied()

    def do_POST(self):
        try:self.post()
        except (SaaSError,ValueError,UnicodeError):self.reply(views.page('Ação não concluída','<p>Confira os dados, a autorização e a validade do formulário. Nada foi aprovado automaticamente.</p><a href="/">Voltar</a>'),400)
        except Exception:self.reply(views.page('Não foi possível concluir','<p>Preserve o estado e tente novamente.</p>'),500)

    def post(self):
        path,_=self.route();fields=self.fields();org=self.server.organization
        if path.startswith('/exercise/'):
            if not set(fields)<= {'csrf','action','answer'}:raise denied()
            capability=path.removeprefix('/exercise/');exercise=self.exercises()
            result=exercise.act(capability,fields.get('csrf',''),fields.get('action',''),fields.get('answer'))
            page=exercise.visit(capability)
            self.reply(views.exercise(capability,page['nonce'],result['lesson'],result['feedback']));return
        self.csrf(fields)
        if path=='/login':
            if set(fields)!= {'csrf','name','password'}:raise denied()
            token=self.training.service.auth.login(fields['name'],fields['password'],org)
            if token is None:raise denied()
            self.reply(views.page('Login concluído','<a href="/">Abrir campanhas</a>'),cookies=[self.set_cookie('sgtraining_session',token)]);return
        token,actor=self.principal()
        if path=='/logout':
            self.training.service.auth.logout(token)
            self.reply(views.page('Sessão encerrada','<a href="/login">Entrar novamente</a>'),cookies=[self.set_cookie('sgtraining_session','',True)]);return
        # Every modifying admin route rechecks the tenant principal inside service transactions.
        if path=='/participant':self.training.participant(token,org,fields.get('name'),fields.get('email'),fields.get('group'),fields.get('authorized')=='yes')
        elif path=='/campaign':
            plan=self.training.create(token,org,fields.get('name'),fields.get('group'),self.origin,fields.get('kind'),runs=int(fields.get('runs','1')),interval_days=int(fields.get('interval','30')),window_days=int(fields.get('window','2')))
            self.reply(views.page('Rascunho criado','<a href="/campaign?id='+plan['campaign']['id']+'">Revisar público e aprovar</a>'));return
        elif path=='/approve':self.training.approve(token,org,fields.get('campaign'),fields.get('approval'))
        elif path=='/state':self.training.state(token,org,fields.get('campaign'),fields.get('state'))
        elif path=='/acknowledge':self.training.acknowledge(token,org,fields.get('job'))
        elif path=='/deliver':
            with self.training.scope(token,org,'web_dispatch',True):pass
            result=run(self.training,limit=20,organization=org)
            self.reply(views.page('Caixas de teste atualizadas','<p>'+str(result['processed'])+' mensagens processadas. Nenhuma entrega externa foi habilitada.</p><a href="/">Voltar às campanhas</a>'));return
        else:raise denied()
        self.reply(views.page('Operação concluída','<a href="/">Voltar às campanhas</a>'))


def create_server(training,organization,port=8777,public_origin=None):
    v.integer(port,0,65535)
    if public_origin is not None:
        public_origin=v.base_url(public_origin)
        if not public_origin.startswith('https://'):raise v.invalid('Origem pública exige HTTPS em proxy TLS confiável; backend continua em loopback.')
    with training.store.transaction() as db:
        if not db.execute('SELECT 1 FROM organizations WHERE id=? AND active=1',(organization,)).fetchone():raise denied()
    return TrainingServer(training,organization,port,public_origin)
