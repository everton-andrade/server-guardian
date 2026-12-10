import hashlib
from email.parser import BytesParser
from email.policy import default
import json
from pathlib import Path
import pytest
from tools.saas import SaaS
from tools.saas.models import SaaSError
from tools.saas.training import Training
from tools.saas.training import privacy,reports
from tools.saas.training.exercises import Exercises
from tools.saas.training.mail import LocalMail,BeforeSendError,SMTPMail
from tools.saas.training.worker import run,lock

PASSWORD='only-a-synthetic-test-password'


@pytest.fixture
def campaign(app):
    service,owner,now=app;org=service.create_organization(owner,'Treinamento')['id'];training=Training(service)
    person=training.participant(owner,org,'Pessoa','pessoa@empresa.test','piloto',True)
    plan=training.create(owner,org,'Exercício','piloto','http://127.0.0.1:8777')
    return training,owner,now,org,person,plan


def approved(campaign,mode='local'):
    training,owner,now,org,person,plan=campaign
    if mode!='local':
        plan=training.create(owner,org,'SMTP exercise','piloto','https://training.empresa.test',delivery_mode=mode)
    training.approve(owner,org,plan['campaign']['id'],plan['approval'])
    return training,owner,now,org,person,plan


def job(training):
    with training.store.transaction() as db:return dict(db.execute('SELECT * FROM training_jobs LIMIT 1').fetchone())


def test_no_unapproved_dispatch_and_no_silent_audience_expansion(campaign):
    training,owner,_,org,_,plan=campaign
    assert run(training)['processed']==0
    training.participant(owner,org,'Outra','outra@empresa.test','piloto',True)
    with pytest.raises(SaaSError):training.approve(owner,org,plan['campaign']['id'],plan['approval'])
    new=training.preview(owner,org,plan['campaign']['id']);assert len(new['audience'])==2
    training.approve(owner,org,plan['campaign']['id'],new['approval'])
    training.participant(owner,org,'Depois','depois@empresa.test','piloto',True)
    assert run(training)['processed']==2


def test_file_delivery_is_idempotent_across_service_restart(campaign):
    training,owner,_,org,_,plan=approved(campaign)
    assert run(training)['items'][0]['status']=='accepted'
    path=next((training.store.directory/'training-mail').glob('*.eml'));before=path.read_bytes()
    body=BytesParser(policy=default).parsebytes(before).get_content()
    assert 'canal de segurança já conhecido' in body and body.count('/exercise/')==1
    assert path.stat().st_mode & 0o777==0o600
    restarted=Training(SaaS(training.store.directory,clock=training.clock,session_ttl=30))
    assert run(restarted)['processed']==0 and path.read_bytes()==before
    report=reports.report(restarted,owner,org,plan['campaign']['id'])
    assert report['accepted_denominator']==1 and 'token_secret' not in json.dumps(report)


def test_scanner_get_is_not_interaction_and_nonce_is_single_use(campaign):
    training,owner,_,org,_,plan=approved(campaign);run(training)
    token=job(training)['token_secret'];exercise=Exercises(training)
    for _ in range(20):page=exercise.visit(token)
    before=reports.report(training,owner,org,plan['campaign']['id'])
    assert before['events']=={'visit_unclassified':1}
    with training.store.transaction() as db:assert db.execute('SELECT count(*) FROM training_challenges').fetchone()[0]<=5
    assert exercise.act(token,page['nonce'],'interact')['exercise'] is True
    with pytest.raises(SaaSError):exercise.act(token,page['nonce'],'interact')
    assert reports.report(training,owner,org,plan['campaign']['id'])['events']['interaction']==1


def test_reports_and_learning_have_distinct_evidence(campaign):
    training,owner,now,org,_,plan=approved(campaign);run(training);token=job(training)['token_secret'];exercise=Exercises(training)
    now[0]+=5
    assert exercise.act(token,exercise.visit(token)['nonce'],'report')['status']=='reported'
    assert exercise.act(token,exercise.visit(token)['nonce'],'learn','wrong')['status']=='quiz_attempt'
    assert exercise.act(token,exercise.visit(token)['nonce'],'learn','canal_conhecido')['status']=='learned'
    now[0]+=10
    training.acknowledge(owner,org,job(training)['id'])
    doc=reports.report(training,owner,org,plan['campaign']['id'])
    assert doc['report_rate']==1 and doc['mean_report_seconds']==5
    assert doc['mean_response_seconds']==10
    assert doc['production_incident'] is False
    assert 'Senha' not in reports.render(doc)


@pytest.mark.parametrize('value',['root\nBcc:other@x.test','missing-at','a@x.test\r\nBcc:b@x.test','a..b@x.test'])
def test_header_injection_and_invalid_addresses_rejected(app,value):
    service,owner,_=app;org=service.create_organization(owner,'A')['id']
    with pytest.raises(SaaSError):Training(service).participant(owner,org,'Pessoa',value,'g',True)


def test_authorization_and_cross_tenant_reads_and_actions(campaign):
    training,owner,_,org,_,plan=campaign;service=training.service
    other=service.create_organization(owner,'Outro')['id']
    service.create_user(owner,other,'admin','admin',PASSWORD);foreign=service.auth.login('admin',PASSWORD,other)
    service.create_user(owner,org,'admin','admin',PASSWORD)
    service.create_user(owner,org,'reader','reader',PASSWORD);reader=service.auth.login('reader',PASSWORD,org)
    with pytest.raises(SaaSError):reports.report(training,foreign,org,plan['campaign']['id'])
    with pytest.raises(SaaSError):training.approve(reader,org,plan['campaign']['id'],plan['approval'])
    with pytest.raises(SaaSError):reports.report(training,reader,org,plan['campaign']['id'],True)
    assert 'participants' not in reports.report(training,reader,org,plan['campaign']['id'])
    with pytest.raises(SaaSError):training.preview(foreign,other,plan['campaign']['id'])


@pytest.mark.parametrize('state',['paused','cancelled'])
def test_pausing_or_cancelling_stops_queue(campaign,state):
    training,owner,_,org,_,plan=approved(campaign)
    training.state(owner,org,plan['campaign']['id'],state)
    assert run(training)['processed']==0


def test_revocation_expiration_and_inactive_person_disable_link(campaign):
    training,owner,now,org,person,plan=approved(campaign);run(training);token=job(training)['token_secret']
    training.participant_state(owner,org,person['id'],False)
    with pytest.raises(SaaSError):Exercises(training).visit(token)
    training.participant_state(owner,org,person['id'],True)
    now[0]+=3*86400
    with pytest.raises(SaaSError):Exercises(training).visit(token)


def test_suspended_tenant_cannot_dispatch(campaign):
    training,owner,_,org,_,_=approved(campaign)
    training.service.set_organization_active(owner,org,False)
    assert run(training)['processed']==0


def test_uncertain_smtp_is_not_automatically_retried(campaign):
    training,*_=approved(campaign,'smtp')
    class BrokenSMTP:
        kind='smtp'
        calls=0
        def deliver(self,job):self.calls+=1;raise TimeoutError('secret details must not be stored')
    adapter=BrokenSMTP();assert run(training,adapter)['items'][0]['status']=='uncertain'
    assert run(training,adapter)['processed']==0 and adapter.calls==1
    assert 'secret details' not in str(job(training))


def test_interrupted_local_dispatch_recovers_without_duplicate(campaign):
    training,*_=approved(campaign);run(training)
    path=next((training.store.directory/'training-mail').glob('*.eml'));before=hashlib.sha256(path.read_bytes()).hexdigest()
    with training.store.transaction() as db:db.execute("UPDATE training_jobs SET state='dispatching',transport='local'")
    assert run(training)['items'][0]['status']=='accepted'
    assert len(list(path.parent.glob('*.eml')))==1 and hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_interrupted_smtp_becomes_uncertain_even_with_local_worker(campaign):
    training,*_=approved(campaign)
    with training.store.transaction() as db:db.execute("UPDATE training_jobs SET state='dispatching',transport='smtp'")
    assert run(training)['processed']==0 and job(training)['state']=='uncertain'


def test_nonreserved_recipient_never_sent_by_default(campaign):
    training,_,_,_,_,_=approved(campaign)
    with training.store.transaction() as db:db.execute("UPDATE training_people SET email='person@real.example'")
    assert run(training)['items'][0]['status']=='failed'
    assert list((training.store.directory/'training-mail').glob('*.eml'))==[]


def test_forget_removes_capability_and_local_message(campaign):
    training,owner,_,org,person,_=approved(campaign);run(training);cap=job(training)['token_secret']
    assert privacy.forget(training,owner,org,person['id'],True)['jobs_removed']==1
    assert list((training.store.directory/'training-mail').glob('*.eml'))==[]
    with pytest.raises(SaaSError):Exercises(training).visit(cap)


def test_real_isolated_database_and_mail_restore(campaign):
    training,owner,_,_,_,_=approved(campaign);run(training)
    before=training.store.path.read_bytes();result=privacy.restore_check(training,owner)
    assert result['training_mail_restored']==1 and result['restored_account_read_verified']
    assert result['original_overwritten'] is False
    assert len(training.store.path.read_bytes())>=len(before)
    assert job(training)['state']=='accepted'


def test_worker_lock_prevents_concurrent_workers(campaign):
    training,*_=approved(campaign)
    with lock(training),pytest.raises(SaaSError,match='worker'):run(training)


def test_bounded_retry_and_scheduled_recurrence(campaign):
    training,owner,now,org,_,_=campaign
    plan=training.create(owner,org,'Mensal','piloto','http://127.0.0.1:8777',runs=2)
    training.approve(owner,org,plan['campaign']['id'],plan['approval'])
    assert run(training)['processed']==1
    now[0]+=30*86400
    assert run(training)['processed']==1


def test_retention_waits_for_window_plus_ninety_days(campaign):
    training,owner,now,org,_,_=approved(campaign);run(training)
    assert privacy.purge(training,owner,org,True)['campaigns_removed']==0
    now[0]+=93*86400;owner=training.service.auth.login('owner',PASSWORD)
    assert privacy.purge(training,owner,org,True)['campaigns_removed']==1
    assert not list((training.store.directory/'training-mail').glob('*.eml'))


def test_schema_reopen_is_additive_and_unknown_version_refused(campaign):
    training,owner,_,org,_,_=campaign
    reopened=Training(SaaS(training.store.directory,clock=training.clock,session_ttl=30))
    assert reopened.service.organization(owner,org)['id']==org
    with training.store.transaction() as db:db.execute('PRAGMA ignore_check_constraints=ON');db.execute('UPDATE training_metadata SET version=99')
    with pytest.raises(SaaSError,match='Schema'):Training(reopened.service)


def test_template_and_transport_are_frozen_by_approval(campaign,monkeypatch):
    from tools.saas.training.mail import TEMPLATES
    training,owner,_,org,_,plan=approved(campaign)
    monkeypatch.setitem(TEMPLATES,'document',dict(subject='Changed after approval',body='Unexpected new content'))
    class WrongTransport:
        kind='smtp'
        def deliver(self,job):raise AssertionError('Wrong transport must not run')
    assert run(training,WrongTransport())['processed']==0
    assert run(training)['processed']==1
    content=next((training.store.directory/'training-mail').glob('*.eml')).read_text()
    assert 'Changed after approval' not in content
    assert training.preview(owner,org,plan['campaign']['id'])['approval']==plan['approval']


def test_comparison_refuses_different_audiences(campaign):
    from tools.saas.training.comparison import compare
    training,owner,_,org,_,plan=approved(campaign);run(training)
    same=training.create(owner,org,'Outra rodada','piloto','http://127.0.0.1:8777')
    training.approve(owner,org,same['campaign']['id'],same['approval'])
    assert compare(training,owner,org,plan['campaign']['id'],same['campaign']['id'])['comparable']
    training.participant(owner,org,'Nova pessoa','nova@a.test','piloto',True)
    different=training.create(owner,org,'Público alterado','piloto','http://127.0.0.1:8777')
    training.approve(owner,org,different['campaign']['id'],different['approval'])
    assert compare(training,owner,org,plan['campaign']['id'],different['campaign']['id'])['comparable'] is False


def test_forget_also_removes_partial_payload_left_by_crash(campaign):
    training,owner,_,org,person,_=approved(campaign);run(training)
    identifier=job(training)['id'];path=training.store.directory/'training-mail'/('.message-'+identifier+'-partial')
    path.write_text('private partial payload');path.chmod(0o600)
    privacy.forget(training,owner,org,person['id'],True)
    assert not list(path.parent.iterdir())


def test_scoped_worker_does_not_recover_other_tenant_dispatch(campaign):
    training,owner,_,org,_,plan=approved(campaign)
    other=training.service.create_organization(owner,'Outro tenant')['id']
    training.participant(owner,other,'Outro','outro@b.test','g',True)
    second=training.create(owner,other,'Outra campanha','g','http://127.0.0.1:8777');training.approve(owner,other,second['campaign']['id'],second['approval'])
    with training.store.transaction() as db:db.execute("UPDATE training_jobs SET state='dispatching',transport='local' WHERE campaign_id=?",(second['campaign']['id'],))
    assert run(training,organization=org)['processed']==1
    with training.store.transaction() as db:assert db.execute('SELECT state FROM training_jobs WHERE campaign_id=?',(second['campaign']['id'],)).fetchone()[0]=='dispatching'


def test_reader_cannot_acknowledge_and_foreign_job_is_hidden(campaign):
    training,owner,_,org,_,_=approved(campaign);run(training)
    training.service.create_user(owner,org,'admin','admin',PASSWORD)
    training.service.create_user(owner,org,'reader','reader',PASSWORD)
    reader=training.service.auth.login('reader',PASSWORD,org)
    current=job(training);Exercises(training).act(current['token_secret'],Exercises(training).visit(current['token_secret'])['nonce'],'report')
    with pytest.raises(SaaSError):training.acknowledge(reader,org,current['id'])
    other=training.service.create_organization(owner,'Other')['id']
    with pytest.raises(SaaSError):training.acknowledge(owner,other,current['id'])
