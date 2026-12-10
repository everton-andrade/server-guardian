import copy
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import pytest
from companies.labs.sectors.scenario import collect
from companies.labs.sectors.scenario.service import prepare,review,approve,generate_scenario,public_profile,export_profile,digest
from companies.labs.sectors.scenario.cli import wizard
from companies.labs.sectors.synthetic.model import SECTORS
from companies.labs.sectors.synthetic.generate import generate
from companies.labs.sectors.synthetic.validate import validate


def profile(sector='banking'):return dict(company='cliente-privado',sector=sector,records=4,seed=7)


@pytest.fixture
def source(tmp_path):
    path=tmp_path/'customer.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE secret_clients(id INTEGER PRIMARY KEY,email TEXT DEFAULT "DEFAULT_SECRET_MUST_NOT_ESCAPE")')
        db.execute('CREATE TABLE private_orders(id INTEGER PRIMARY KEY,client INTEGER REFERENCES secret_clients(id),note TEXT)')
        db.execute('INSERT INTO secret_clients VALUES(1,"ROW_SECRET_MUST_NOT_ESCAPE@example.test")')
        db.execute('INSERT INTO private_orders VALUES(1,1,"BANK_PASSWORD_MUST_NOT_ESCAPE")')
    return path


def collect_fixture(source):return collect.sqlite_schema(source,['secret_clients','private_orders'])


def test_collector_only_reads_selected_metadata_without_values_paths_or_defaults(source):
    queries=[];before=hashlib.sha256(source.read_bytes()).hexdigest()
    def connect(*args,**kwargs):
        assert 'mode=ro' in args[0] and kwargs['uri'] is True
        db=sqlite3.connect(*args,**kwargs);db.set_trace_callback(queries.append);return db
    metadata=collect.sqlite_schema(source,['secret_clients','private_orders'],connect=connect)
    text=json.dumps(metadata)
    for secret in ['ROW_SECRET','DEFAULT_SECRET','BANK_PASSWORD',str(source)]:assert secret not in text
    assert metadata['not_collected'] and metadata['tables'][1]['foreign_keys'][0]['target']=='secret_clients'
    assert all('FROM secret_clients' not in q and 'FROM private_orders' not in q and 'COUNT(*)' not in q.upper() for q in queries)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before


def test_review_approval_and_generation_are_local_no_network(source,tmp_path,monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**kw:pytest.fail('No network in local scenario flow'))
    directory=tmp_path/'scenario';source_bytes=source.read_bytes();r=prepare(profile(),collect_fixture(source),directory)
    assert r['external_transmission'] is False and r['source_rows_collected'] is False
    assert (directory/'REVISAO.html').exists() and not (directory/'generated').exists()
    with pytest.raises(ValueError):generate_scenario(directory)
    approve(directory,r['review_sha256'],'GERAR');result=generate_scenario(directory)
    assert result['source_database_modified'] is False and source.read_bytes()==source_bytes
    with sqlite3.connect(directory/'customer-shape.sqlite3') as db:
        assert db.execute('SELECT count(*) FROM secret_clients').fetchone()[0]==4
        assert db.execute('SELECT count(*) FROM private_orders o LEFT JOIN secret_clients c ON o.client=c.id WHERE c.id IS NULL').fetchone()[0]==0
        assert 'ROW_SECRET' not in str(db.execute('SELECT * FROM secret_clients').fetchall())
    assert not list(directory.rglob('*.eml'))
    with pytest.raises(FileExistsError):generate_scenario(directory)


def test_changed_profile_and_wrong_confirmation_invalidate_approval(tmp_path):
    directory=tmp_path/'scenario';r=prepare(profile(),collect.manual(),directory)
    with pytest.raises(ValueError):approve(directory,'wrong','GERAR')
    with pytest.raises(ValueError):approve(directory,r['review_sha256'],'sim')
    approve(directory,r['review_sha256'],'GERAR')
    value=json.loads((directory/'draft.json').read_text());value['generation']['records']=5
    (directory/'draft.json').write_text(json.dumps(value))
    with pytest.raises(ValueError):generate_scenario(directory)


def test_export_requires_separate_payload_consent_and_strips_names(source,tmp_path):
    directory=tmp_path/'scenario';r=prepare(profile(),collect_fixture(source),directory);approve(directory,r['review_sha256'],'GERAR')
    with pytest.raises(ValueError):export_profile(directory,tmp_path/'export.json',r['review_sha256'],'EXPORTAR')
    public=public_profile(directory);text=json.dumps(public)
    for secret in ['secret_clients','private_orders','cliente-privado','ROW_SECRET','BANK_PASSWORD',str(source),'email','note']:assert secret not in text
    with pytest.raises(ValueError):export_profile(directory,tmp_path/'export.json',digest(public),'GERAR')
    result=export_profile(directory,tmp_path/'export.json',digest(public),'EXPORTAR')
    assert result['external_transmission'] is False and (tmp_path/'export.json').stat().st_mode&0o077==0
    with pytest.raises(ValueError):export_profile(directory,tmp_path/'export.json',digest(public),'EXPORTAR')


def test_openapi_drops_examples_servers_and_refuses_remote_reference(tmp_path):
    doc=dict(openapi='3.0.3',servers=[{'url':'https://user:SECRET@bank.example.test'}],components=dict(schemas=dict(Person=dict(type='object',properties=dict(id=dict(type='integer'),name=dict(type='string',example='CUSTOMER_SECRET',default='DEFAULT_SECRET'))))))
    path=tmp_path/'api.json';path.write_text(json.dumps(doc));metadata=collect.openapi_schema(path,['Person'])
    assert 'SECRET' not in json.dumps(metadata)
    doc['components']['schemas']['Person']['properties']['name']={'$ref':'https://example.test/remote.json'};path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):collect.openapi_schema(path,['Person'])


def test_settings_are_allowlisted_and_cannot_carry_secrets(tmp_path):
    path=tmp_path/'config.json';data=dict(schema='sg.lab.settings.v1',os=dict(id='debian',major=13),applications=[dict(kind='database',major=17)])
    path.write_text(json.dumps(data));assert collect.settings(path)['os']['major']==13
    data['password']='secret';path.write_text(json.dumps(data))
    with pytest.raises(ValueError):collect.settings(path)


def test_missing_parent_view_symlink_and_executable_types_are_not_silently_accepted(source,tmp_path):
    with sqlite3.connect(source) as db:db.execute('CREATE VIEW secret_view AS SELECT * FROM secret_clients')
    with pytest.raises(ValueError):collect.sqlite_schema(source,['secret_view'])
    (tmp_path/'link').symlink_to(source)
    with pytest.raises(ValueError):collect.sqlite_schema(tmp_path/'link',['secret_clients'])
    directory=tmp_path/'partial';r=prepare(profile(),collect.sqlite_schema(source,['private_orders']),directory)
    assert r['unresolved_references']==1
    approve(directory,r['review_sha256'],'GERAR')
    with pytest.raises(ValueError):generate_scenario(directory)
    assert not (directory/'generated').exists()
    malicious=collect_fixture(source);malicious['tables'][0]['columns'][0]['type']='INTEGER); ATTACH DATABASE'
    with pytest.raises(ValueError):prepare(profile(),malicious,tmp_path/'malicious')


def test_wizard_cancels_before_read_and_before_generation(tmp_path):
    answers=iter(['demo','1','4','sqlite','/does/not/exist','CANCELAR'])
    result=wizard(tmp_path/'no-read',lambda q:next(answers),lambda s:None)
    assert result['status']=='cancelled_before_collection' and not (tmp_path/'no-read').exists()
    answers=iter(['demo','1','4','manual','CANCELAR'])
    result=wizard(tmp_path/'draft',lambda q:next(answers),lambda s:None)
    assert result['status']=='draft_saved_not_approved' and not (tmp_path/'draft/generated').exists()


@pytest.mark.parametrize('sector',SECTORS)
def test_all_fourteen_sectors_can_be_prepared_approved_and_generated(sector,tmp_path):
    directory=tmp_path/sector;r=prepare(profile(sector),collect.manual(),directory);approve(directory,r['review_sha256'],'GERAR')
    assert generate_scenario(directory)['status']=='generated'


@pytest.mark.parametrize('sector,table,field',[
 ('logistics','shipment_events','sequence_units'),('ecommerce','settlements','captured_cents'),('services','service_jobs','total_cents'),
 ('agro','harvests','stock_units'),('healthcare','health_charges','amount_cents'),('education','classes','enrolled_units'),
 ('insurance','policies','paid_claims_cents'),('construction','activities','total_cents'),('utilities','bills','amount_cents'),('nonprofit','social_projects','balance_cents')])
def test_each_added_sector_rejects_broken_business_invariants(sector,table,field):
    data=generate(profile(sector));data['tables'][table][0][field]+=1
    assert validate(data)['status']=='failed'


def test_composite_keys_and_cycles_generate_coherent_local_structure(tmp_path):
    source=tmp_path/'composite.sqlite3'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE parent(a INTEGER,b TEXT,PRIMARY KEY(a,b))')
        db.execute('CREATE TABLE child(a INTEGER,b TEXT,FOREIGN KEY(a,b) REFERENCES parent(a,b))')
        db.execute('CREATE TABLE first(id INTEGER PRIMARY KEY,other INTEGER REFERENCES second(id))')
        db.execute('CREATE TABLE second(id INTEGER PRIMARY KEY,other INTEGER REFERENCES first(id))')
    metadata=collect.sqlite_schema(source,['parent','child','first','second']);directory=tmp_path/'scenario'
    r=prepare(profile(),metadata,directory);approve(directory,r['review_sha256'],'GERAR');generate_scenario(directory)
    with sqlite3.connect(directory/'customer-shape.sqlite3') as db:
        assert db.execute('SELECT count(*) FROM child c JOIN parent p ON c.a=p.a AND c.b=p.b').fetchone()[0]==4
        assert db.execute('SELECT count(*) FROM first f JOIN second s ON f.other=s.id AND s.other=f.id').fetchone()[0]==4


def test_export_source_identifiers_never_become_sql_or_html_commands(tmp_path):
    source=tmp_path/'quoted.sqlite3';table='client";DROP TABLE other;--';field='<script>alert(1)</script>'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE "'+table.replace('"','""')+'"("'+field+'" TEXT)')
    directory=tmp_path/'scenario';metadata=collect.sqlite_schema(source,[table]);r=prepare(profile(),metadata,directory)
    html=(directory/'REVISAO.html').read_text();assert '<script>alert' not in html and '&lt;script&gt;' in html
    approve(directory,r['review_sha256'],'GERAR');generate_scenario(directory)
    assert table not in json.dumps(public_profile(directory))
    with sqlite3.connect(directory/'customer-shape.sqlite3') as db:assert db.execute('SELECT count(*) FROM "'+table.replace('"','""')+'"').fetchone()[0]==4
