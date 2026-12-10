import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import pytest
from companies.labs import synthetic_data,validate_synthetic_data
from companies.labs.sectors.synthetic.model import SECTORS,Profile
from companies.labs.sectors.synthetic.storage import export,check,ROOT
from companies.labs.sectors.synthetic.cli import suite


@pytest.mark.parametrize('sector',SECTORS)
def test_sector_rules_reproducible_and_company_scoped(sector,tmp_path):
    profile=dict(company='alpha',sector=sector,records=8,seed=42)
    data=synthetic_data(profile);assert validate_synthetic_data(data)['status']=='passed'
    assert data==synthetic_data(profile)
    other=synthetic_data(dict(profile,company='beta'))
    assert {r['id'] for rows in data['tables'].values() for r in rows}.isdisjoint({r['id'] for rows in other['tables'].values() for r in rows})
    first=tmp_path/'first';second=tmp_path/'second';export(data,first);export(data,second)
    assert (first/'data.json').read_bytes()==(second/'data.json').read_bytes()
    assert check(first)['status']=='passed'
    with sqlite3.connect(first/'dataset.sqlite3') as db:
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert db.execute('SELECT count(*) FROM parties').fetchone()[0]==8
    # Export also handles a JSON round-trip, which may reorder table keys.
    export(json.loads(json.dumps(data,sort_keys=True)),tmp_path/'round-trip')


@pytest.mark.parametrize('sector,table,field',[('banking','entries','amount_cents'),('commerce','orders','total_cents'),('industry','batches','consumed_units'),('public','commitments','paid_cents')])
def test_each_sector_detects_inconsistent_values(sector,table,field,tmp_path):
    data=synthetic_data(dict(company='alpha',sector=sector,records=8,seed=5));data['tables'][table][0][field]+=1
    assert validate_synthetic_data(data)['status']=='failed'
    with pytest.raises(ValueError):export(data,tmp_path/'bad')
    assert not (tmp_path/'bad').exists()


def test_dangling_and_cross_company_references_are_rejected():
    data=synthetic_data(dict(company='alpha',sector='banking',records=3,seed=1))
    data['tables']['accounts'][0]['party']='beta:party:000000'
    assert validate_synthetic_data(data)['status']=='failed'
    data['tables']['parties'][0]['company']='beta'
    assert 'company isolation in parties' in validate_synthetic_data(data)['errors']


@pytest.mark.parametrize('update',[dict(company='../escape'),dict(records=True),dict(records=10001),dict(seed=-1),dict(sector='unimplemented'),dict(secret='not-accepted')])
def test_profiles_are_closed_and_bounded(update):
    profile=dict(company='alpha',sector='commerce',records=3,seed=42);profile.update(update)
    with pytest.raises((ValueError,TypeError)):synthetic_data(profile)


def test_exports_refuse_source_overwrite_tampering_and_symlinks(tmp_path):
    data=synthetic_data(dict(company='alpha',sector='commerce',records=3,seed=42))
    with pytest.raises(ValueError):export(data,ROOT/'generated-data')
    export(data,tmp_path/'data')
    with pytest.raises(FileExistsError):export(data,tmp_path/'data')
    (tmp_path/'data/data.json').write_text('{}')
    with pytest.raises(ValueError):check(tmp_path/'data')
    (tmp_path/'link').symlink_to(tmp_path/'data',target_is_directory=True)
    with pytest.raises(ValueError):check(tmp_path/'link')


def test_malformed_row_cannot_inject_sql(tmp_path):
    data=synthetic_data(dict(company='alpha',sector='commerce',records=3,seed=42))
    data['tables']['parties'][0]['x); DROP TABLE parties;--']='bad'
    with pytest.raises(ValueError):export(data,tmp_path/'bad')


def test_suite_keeps_companies_separate_and_refuses_duplicate_names(tmp_path):
    profiles=[dict(company='company'+str(i),sector=sector,records=3,seed=7) for i,sector in enumerate(SECTORS)]
    report=suite(profiles,tmp_path/'suite');assert len(report['companies'])==len(SECTORS)
    for profile in profiles:assert check(tmp_path/'suite'/profile['company'])['company']==profile['company']
    with pytest.raises(ValueError):suite([profiles[0],profiles[0]],tmp_path/'duplicates')
    assert not (tmp_path/'duplicates').exists()


def test_openapi_examples_are_bounded_and_have_no_write_routes():
    from companies.labs.sectors.synthetic.prism import specification,command
    data=synthetic_data(dict(company='alpha',sector='banking',records=30,seed=1));spec=specification(data)
    for path,methods in spec['paths'].items():
        assert path.startswith('/companies/alpha/') and set(methods)=={'get'}
        body=methods['get']['responses']['200']['content']['application/json']['example']
        assert body['synthetic'] is True and len(body['items'])<=25
    with pytest.raises(ValueError):command('/tmp/nonexistent.json',port=8080)


def test_amlsim_refuses_different_upstream_before_creating_output(tmp_path,monkeypatch):
    from companies.labs.sectors.synthetic.amlsim import graph
    monkeypatch.setattr(subprocess,'check_output',lambda *a,**kw:'wrong-revision')
    with pytest.raises(ValueError):graph(tmp_path,sys.executable,tmp_path/'output')
    assert not (tmp_path/'output').exists()


@pytest.mark.parametrize('sector',SECTORS)
def test_real_sqlite_reopen_and_rollback_preserve_original(sector,tmp_path):
    from companies.labs.sectors.synthetic.recovery import rehearse
    export(synthetic_data(dict(company='alpha',sector=sector,records=4,seed=4)),tmp_path/'data')
    result=rehearse(tmp_path/'data')
    assert result['status']=='passed' and result['mutation_exercised'] and result['rollback_verified'] and result['original_unchanged']
