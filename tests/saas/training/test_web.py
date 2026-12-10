from contextlib import contextmanager
from html.parser import HTMLParser
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
from threading import Thread
from urllib.parse import urlencode
import pytest
from tools.saas.training import Training
from tools.saas.training.web import create_server
from tools.saas.training.worker import run
from tools.saas.training import reports

PASSWORD='only-a-synthetic-test-password'


class FormParser(HTMLParser):
    def __init__(self):super().__init__();self.csrf='';self.approval=''
    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        if tag=='input' and data.get('name') in ('csrf','approval'):setattr(self,data['name'],data.get('value',''))


class Client:
    def __init__(self,server):self.port=server.server_port;self.origin='http://127.0.0.1:'+str(self.port);self.cookies={};self.csrf=''
    def request(self,path='/',fields=None,origin=True,host=None):
        connection=HTTPConnection('127.0.0.1',self.port,timeout=10)
        headers={'Cookie':'; '.join(k+'='+v for k,v in self.cookies.items())}
        if host:headers['Host']=host
        body=None
        if fields is not None:
            body=urlencode(fields);headers['Content-Type']='application/x-www-form-urlencoded'
            if origin:headers['Origin']=self.origin if origin is True else origin
        connection.request('POST' if fields is not None else 'GET',path,body,headers)
        response=connection.getresponse();data=response.read().decode();status=response.status;received=response.getheaders()
        for key,value in received:
            if key.lower()=='set-cookie':
                jar=SimpleCookie();jar.load(value)
                for name,item in jar.items():self.cookies[name]=item.value
        parser=FormParser();parser.feed(data)
        if parser.csrf:self.csrf=parser.csrf
        connection.close();return status,data,received,parser

    def post(self,path,**fields):return self.request(path,dict(csrf=self.csrf,**fields))
    def login(self,name='admin'):
        self.request('/login');assert self.post('/login',name=name,password=PASSWORD)[0]==200


@pytest.fixture
def web(app):
    service,owner,now=app;org=service.create_organization(owner,'Web lab')['id'];training=Training(service)
    service.create_user(owner,org,'admin','admin',PASSWORD);service.create_user(owner,org,'reader','reader',PASSWORD)
    server=create_server(training,org,0);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield training,owner,org,server,Client(server)
    finally:server.shutdown();server.server_close();thread.join(timeout=5)


def test_entire_admin_http_cycle_and_private_json(web):
    training,owner,org,server,client=web
    assert client.request('/')[0]==401
    client.login();client.request('/')
    assert client.post('/participant',name='Pessoa',email='pessoa@company.test',group='piloto',authorized='yes')[0]==200
    client.request('/')
    assert client.post('/campaign',name='Exercício',group='piloto',kind='response',runs='1',interval='30',window='2')[0]==200
    identifier=reports.listing(training,owner,org)[0]['id']
    status,body,_,form=client.request('/campaign?id='+identifier)
    assert status==200 and 'pessoa@company.test' in body and 'Mensagem deste plano' in body
    assert client.post('/approve',campaign=identifier,approval=form.approval)[0]==200
    client.request('/')
    assert client.post('/deliver')[0]==200
    status,body,headers,_=client.request('/report.json?id='+identifier);doc=json.loads(body)
    assert status==200 and doc['counts']['accepted']==1
    assert 'participants' not in doc and 'token_secret' not in body
    assert dict(headers)['Cache-Control']=='no-store'


def test_post_requires_matching_origin_and_csrf(web):
    training,owner,org,_,client=web;client.login();client.request('/')
    fields=dict(csrf=client.csrf,name='Wrong',email='wrong@a.test',group='g',authorized='yes')
    assert client.request('/participant',fields,origin='https://untrusted.invalid')[0]==400
    assert client.request('/participant',fields,origin=False)[0]==400
    fields['csrf']='invalid'
    assert client.request('/participant',fields)[0]==400
    assert training.participants(owner,org)==[]


def test_host_rebinding_and_reader_admin_attempt_are_rejected(web):
    training,owner,org,_,client=web
    assert client.request('/',host='untrusted.invalid')[0]==404
    client.login('reader');client.request('/')
    assert client.request('/mailbox')[0]==404
    assert client.post('/participant',name='Wrong',email='wrong@a.test',group='g',authorized='yes')[0]==400
    assert training.participants(owner,org)==[]


def test_public_get_prefetch_and_explicit_learning(web):
    training,owner,org,server,_=web
    training.participant(owner,org,'Pessoa','person@a.test','g',True)
    plan=training.create(owner,org,'Exercício','g','http://127.0.0.1:'+str(server.server_port));identifier=plan['campaign']['id']
    training.approve(owner,org,identifier,plan['approval']);run(training)
    with training.store.transaction() as db:cap=db.execute('SELECT token_secret FROM training_jobs').fetchone()[0]
    public=Client(server);path='/exercise/'+cap
    for _ in range(3):status,_,_,_=public.request(path);assert status==200
    assert reports.report(training,owner,org,identifier)['events']=={'visit_unclassified':1}
    assert public.post(path,action='interact')[0]==200
    status,body,_,_=public.post(path,action='learn',answer='canal_conhecido')
    assert status==200 and 'Este é um exercício de treinamento' in body and 'Resposta correta' in body
    doc=reports.report(training,owner,org,identifier)
    assert doc['events']['interaction']==1 and doc['events']['learned']==1
    assert public.post(path,action='report',password='must-not-be-recorded')[0]==400


def test_xss_is_escaped_and_cross_tenant_campaign_hidden(web):
    training,owner,org,_,client=web;client.login()
    training.participant(owner,org,'<script>alert(1)</script>','person@a.test','g',True)
    plan=training.create(owner,org,'<script>campaign</script>','g','http://127.0.0.1:8777')
    status,body,_,_=client.request('/campaign?id='+plan['campaign']['id'])
    assert status==200 and '<script>' not in body and '&lt;script&gt;' in body
    other=training.service.create_organization(owner,'Other')['id'];training.participant(owner,other,'Other','other@b.test','g',True)
    foreign=training.create(owner,other,'Secret other campaign','g','http://127.0.0.1:8777')
    status,body,_,_=client.request('/campaign?id='+foreign['campaign']['id'])
    assert status==404 and 'Secret other' not in body


def test_cookie_scope_and_logout_revoke_session(web):
    training,owner,org,_,client=web
    client.request('/login');status,_,headers,_=client.post('/login',name='admin',password=PASSWORD)
    values=[v for k,v in headers if k.lower()=='set-cookie']
    assert status==200 and all('HttpOnly' in v and 'SameSite=Strict' in v for v in values)
    client.request('/');assert client.post('/logout')[0]==200
    assert client.request('/')[0]==401


def test_dashboard_has_unique_ids_and_labels_target_existing_controls(web):
    _,_,_,_,client=web;client.login();_,body,_,_=client.request('/')
    class Labels(HTMLParser):
        def __init__(self):super().__init__();self.ids=[];self.targets=[]
        def handle_starttag(self,tag,attrs):
            data=dict(attrs)
            if 'id' in data:self.ids.append(data['id'])
            if tag=='label' and 'for' in data:self.targets.append(data['for'])
    labels=Labels();labels.feed(body)
    assert len(labels.ids)==len(set(labels.ids)) and set(labels.targets)<=set(labels.ids)


def test_public_proxy_origin_only_serves_own_exercises(app):
    service,owner,_=app;org=service.create_organization(owner,'Public exercise lab')['id'];training=Training(service)
    origin='https://training.company.test'
    training.participant(owner,org,'Pessoa','person@company.test','g',True)
    plan=training.create(owner,org,'Exercise','g',origin,delivery_mode='smtp');training.approve(owner,org,plan['campaign']['id'],plan['approval'])
    class FixtureSMTP:
        kind='smtp'
        def deliver(self,job):return 'fixture_only'
    run(training,FixtureSMTP())
    with training.store.transaction() as db:cap=db.execute('SELECT token_secret FROM training_jobs').fetchone()[0]
    server=create_server(training,org,0,origin);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        client=Client(server);host='training.company.test';path='/exercise/'+cap
        assert client.request('/login',host=host)[0]==404
        assert client.request('/',host=host)[0]==404
        assert client.request(path,host=host)[0]==200
        assert client.request(path,dict(csrf=client.csrf,action='report'),origin=origin,host=host)[0]==200
        assert reports.report(training,owner,org,plan['campaign']['id'])['events']['reported']==1
        other=service.create_organization(owner,'Another org')['id'];training.participant(owner,other,'Other','other@a.test','g',True)
        second=training.create(owner,other,'Other exercise','g',origin,delivery_mode='smtp');training.approve(owner,other,second['campaign']['id'],second['approval']);run(training,FixtureSMTP())
        with training.store.transaction() as db:foreign=db.execute('SELECT token_secret FROM training_jobs WHERE campaign_id=?',(second['campaign']['id'],)).fetchone()[0]
        assert client.request('/exercise/'+foreign,host=host)[0]==404
    finally:server.shutdown();server.server_close();thread.join(timeout=5)
