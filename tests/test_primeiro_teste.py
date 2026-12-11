import json
from pathlib import Path
from uuid import uuid4

import pytest
from companies.platform.sectors.interface import primeiro_teste as ui


def fixture(tmp_path, monkeypatch, before):
    tx = str(uuid4())
    (tmp_path / 'transacao.txt').write_text(tx)
    (tmp_path / 'antes.json').write_text(json.dumps({
        'control': {'control_id':ui.CONTROL}, 'request': {'operation':'status','execution_id':tx},
        'result': {'value_after':before}}))
    (tmp_path / 'controller').mkdir()
    for p in ('servidor.json','controller/identity.json','sg-controls'):
        (tmp_path / p).touch()
    monkeypatch.setattr(ui,'STATE',tmp_path)
    monkeypatch.setattr(ui,'BASE',tmp_path)
    monkeypatch.setattr(ui,'run',lambda *args,**kwargs: None)


def test_compliant_host_never_runs_apply(tmp_path,monkeypatch,capsys):
    fixture(tmp_path,monkeypatch,2)
    monkeypatch.setattr(ui,'receipt',lambda *a:pytest.fail('unexpected request'))
    ui.transaction()
    assert 'Já protegido' in capsys.readouterr().out


@pytest.mark.parametrize('phase,confirmed,expected', [
    ('unknown',False,['status']),('unknown',True,['status','apply']),
    ('applied',False,['status']),('applied',True,['status','rollback']),
    ('restored',False,['status'])])
def test_transaction_preserves_choice_and_recovery(tmp_path,monkeypatch,phase,confirmed,expected):
    fixture(tmp_path,monkeypatch,0)
    monkeypatch.setattr(ui,'review',lambda _:confirmed)
    calls=[]
    def receipt(action,*args):
        calls.append(action)
        return dict(phase={'apply':'applied','rollback':'restoring'}.get(action,phase),
                    value_after=2 if action=='apply' or phase=='applied' else 0,
                    persistence={'restoration_verified_after_reboot':phase=='restored'})
    monkeypatch.setattr(ui,'receipt',receipt)
    ui.transaction()
    assert calls==expected
