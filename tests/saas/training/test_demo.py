import json
from pathlib import Path
import subprocess
import sys
from tools.saas import SaaS
from tools.saas.training import Training
from tools.saas.training.worker import run

ROOT=Path(__file__).resolve().parents[3]


def test_one_command_demo_has_random_private_credentials_and_no_approval(tmp_path):
    secrets=[]
    for number in range(2):
        target=tmp_path/str(number)
        result=subprocess.run([sys.executable,str(ROOT/'guardian-training-demo.py'),'--output',str(target)],capture_output=True,text=True,check=True)
        credentials=target/'ACESSO-LOCAL.txt';lines=credentials.read_text().splitlines();password=next(line.split(': ',1)[1] for line in lines if line.startswith('Senha:'))
        assert len(password)>=24 and password not in result.stdout+result.stderr
        assert credentials.stat().st_mode & 0o777==0o600
        training=Training(SaaS(target/'state'));assert run(training)['processed']==0
        with training.store.transaction() as db:assert db.execute('SELECT status FROM training_campaigns').fetchone()[0]=='draft'
        secrets.append(password)
        again=subprocess.run([sys.executable,str(ROOT/'guardian-training-demo.py'),'--output',str(target)],capture_output=True,text=True)
        assert again.returncode!=0 and credentials.read_text().splitlines()==lines
    assert secrets[0]!=secrets[1]
