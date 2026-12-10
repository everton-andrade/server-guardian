"""CLI state compatibility through old code, new code, old code and new code."""
import argparse,hashlib,json,subprocess,sys,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_identity import identity


def acceptance(baseline):
    count=0;checks=[]
    with tempfile.TemporaryDirectory(prefix='guardian-training-update-') as temporary:
        root=Path(temporary);old=root/'old';old.mkdir();archive=root/'source.tar'
        revision=subprocess.check_output(['git','rev-parse','--verify',baseline+'^{commit}'],cwd=ROOT,text=True).strip()
        subprocess.run(['git','archive','--format=tar','--output',str(archive),revision],cwd=ROOT,check=True)
        with tarfile.open(archive) as source:source.extractall(old,filter='data')
        state=root/'state';secret='synthetic-update-password-only'
        def call(code,*args,password=None):
            nonlocal count
            result=subprocess.run([sys.executable,str(code/'guardian-saas.py'),'--state',str(state),'--json',*args],input=secret+'\n' if password else None,text=True,capture_output=True,timeout=30,cwd=code)
            count+=1;document=json.loads(result.stdout)
            assert result.returncode==0 and document['ok'],(args[0],document)
            assert secret not in result.stdout+result.stderr
            return document['result']
        call(old,'init','--name','owner','--password-stdin',password=True);call(old,'login','--name','owner','--password-stdin',password=True)
        org=call(old,'org-create','--name','Cliente preservado')['id']
        before=call(old,'org-show','--organization',org)
        call(ROOT,'training-person-add','--organization',org,'--name','Pessoa','--email','person@company.test','--group','piloto','--authorized')
        plan=call(ROOT,'training-create','--organization',org,'--name','Após update','--group','piloto','--base-url','http://127.0.0.1:8777','--runs','2')
        campaign=plan['campaign']['id'];call(ROOT,'training-approve','--organization',org,'--campaign',campaign,'--approve',plan['approval'])
        assert call(ROOT,'training-worker')['processed']==1
        message=next((state/'training-mail').glob('*.eml'));digest=hashlib.sha256(message.read_bytes()).hexdigest()
        assert call(old,'org-show','--organization',org)==before
        assert call(ROOT,'training-worker')['processed']==0
        report=call(ROOT,'training-report','--organization',org,'--campaign',campaign)
        assert report['counts']=={'accepted':1,'queued':1}
        assert hashlib.sha256(message.read_bytes()).hexdigest()==digest and len(list(message.parent.glob('*.eml')))==1
        checks=['dev6_account_state_read_by_dev7','additive_training_extension','dev6_code_reads_original_accounts_after_extension','dev7_resumes_without_duplicate','private_message_preserved','future_approved_run_preserved']
    return dict(schema='sg.training.update.acceptance.v1',status='passed',baseline_revision=revision,product=identity(ROOT),commands_executed=count,checks=[dict(name=name,status='passed') for name in checks],scope='Real old/new CLI code in separate local processes against the same SQLite. No OS package installation, VM, root broker or active-state overwrite. Future work still needs native dev7 qualification.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--baseline',default='4265a868fcd4e7a1ed5ec8a78ee4af7f5ffac958');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=acceptance(args.baseline);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='passed',checks=len(result['checks']),commands=result['commands_executed'])))
