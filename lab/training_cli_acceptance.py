"""Real subprocess CLI training cycle on disposable local data; no external mail."""
from pathlib import Path
from email.parser import BytesParser
from email.policy import default
import argparse,json,os,re,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.saas import SaaS
from tools.saas.training import Training
from tools.saas.training.exercises import Exercises
from tools.saas.models import SaaSError
from tools.saas.authentication import token_hash
from tools.release_identity import identity


def acceptance():
    checks=[];count=0
    with tempfile.TemporaryDirectory(prefix='guardian-training-cli-') as temporary:
        directory=Path(temporary);state=directory/'state';session=state/'session.token'
        secret='disposable-training-password-only'
        def call(*args,password=None,ok=True,session_file=None):
            nonlocal count
            command=[sys.executable,str(ROOT/'guardian-saas.py'),'--state',str(state),'--json']
            if session_file:command+=['--session-file',str(session_file)]
            result=subprocess.run(command+list(args),input=password+'\n' if password else None,text=True,capture_output=True,timeout=30)
            count+=1
            data=json.loads(result.stdout)
            assert secret not in result.stdout+result.stderr
            assert data['ok']==ok and result.returncode==(0 if ok else 1),(args[0],data)
            return data.get('result',data.get('error'))
        call('init','--name','owner','--password-stdin',password=secret)
        call('login','--name','owner','--password-stdin',password=secret)
        org=call('org-create','--name','Cliente de laboratório')['id']
        call('user-add','--organization',org,'--name','admin','--role','admin','--password-stdin',password=secret)
        call('user-add','--organization',org,'--name','leitor','--role','reader','--password-stdin',password=secret)
        person=call('training-person-add','--organization',org,'--name','Pessoa Piloto','--email','piloto@cliente.test','--group','piloto','--authorized')
        call('training-person-add','--organization',org,'--name','Outra Pessoa','--email','outra@cliente.test','--group','outro','--authorized')
        plan=call('training-create','--organization',org,'--name','Triagem mensal','--group','piloto','--base-url','http://127.0.0.1:8777','--kind','response','--runs','2')
        campaign=plan['campaign']['id'];common=['--organization',org,'--campaign',campaign]
        assert call('training-worker')['processed']==0
        checks.append('unapproved_campaign_cannot_dispatch')
        reader_file=state/'reader.token'
        call('login','--name','leitor','--organization',org,'--password-stdin',password=secret,session_file=reader_file)
        call('training-approve',*common,'--approve',plan['approval'],ok=False,session_file=reader_file)
        call('training-report',*common,'--individual',ok=False,session_file=reader_file)
        checks.append('reader_cannot_approve_or_read_individuals')
        call('training-approve',*common,'--approve',plan['approval'])
        assert call('training-worker')['processed']==1
        assert call('training-worker')['processed']==0
        messages=list((state/'training-mail').glob('*.eml'));assert len(messages)==1
        assert b'piloto@cliente.test' in messages[0].read_bytes() and b'outra@cliente.test' not in messages[0].read_bytes()
        checks.extend(['selected_group_only','worker_restart_does_not_duplicate','recurrence_future_run_waits'])
        body=BytesParser(policy=default).parsebytes(messages[0].read_bytes()).get_content()
        capability=re.search(r'/exercise/([A-Za-z0-9_-]{43})',body).group(1)
        service=SaaS(state);training=Training(service);exercise=Exercises(training)
        for _ in range(3):exercise.visit(capability)
        before=call('training-report',*common,session_file=reader_file)
        assert before['events']=={'visit_unclassified':1}
        exercise.act(capability,exercise.visit(capability)['nonce'],'report')
        exercise.act(capability,exercise.visit(capability)['nonce'],'interact')
        exercise.act(capability,exercise.visit(capability)['nonce'],'learn','canal_conhecido')
        with training.store.transaction() as db:identifier=db.execute('SELECT id FROM training_jobs WHERE token_hash=?',(token_hash(capability),)).fetchone()[0]
        call('training-acknowledge','--organization',org,'--job',identifier)
        result=call('training-report',*common,'--export-dir',str(directory/'report'))
        document=result['document'];assert document['events']['reported']==1 and document['events']['learned']==1
        assert document['production_incident'] is False and document['counts']['queued']==1
        assert capability not in json.dumps(result) and capability not in (directory/'report/relatorio.html').read_text()
        checks.extend(['scanner_not_counted_as_interaction','report_and_learning_recorded','operator_response_recorded','html_json_without_capability_leak','exercise_separate_from_incident'])
        restored=call('training-restore-check');assert restored['training_mail_restored']==1 and restored['original_overwritten'] is False
        checks.append('real_isolated_database_and_mail_restore')
        call('training-state',*common,'--status','paused')
        try:exercise.visit(capability)
        except SaaSError:pass
        else:raise AssertionError('Paused link remained active')
        call('training-state',*common,'--status','approved')
        call('training-forget','--organization',org,'--person',person['id'],'--confirm')
        assert not list((state/'training-mail').glob('*.eml'))
        checks.extend(['pause_revokes_exercise_link','forget_removes_local_payload_and_capability'])
    return dict(schema='sg.training.cli.acceptance.v1',status='passed',product=identity(ROOT),python=sys.version.split()[0],commands_executed=count,checks=[dict(name=name,status='passed') for name in checks],scope='Real CLI processes and SQLite, local .eml capture and isolated recovery. Exercise service invoked directly; HTTP/browser acceptance separate. No external mail or physical-host certification.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=acceptance();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],checks=len(result['checks']),commands=result['commands_executed'])))
