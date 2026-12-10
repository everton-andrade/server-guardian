import copy
import json
from pathlib import Path
import subprocess
import sys
import pytest
from companies.audit.sectors.debian_security.engine import observe,MANUAL
from companies.audit.sectors.debian_security.report import export
from companies.audit.sectors.debian_security.probes import Probes
from companies.platform import controls


def fixture():
    ssh=dict(status='available',syntax_valid=True,match_context_verified=True,values=dict(permitrootlogin='no',passwordauthentication='no',pubkeyauthentication='yes'))
    diagnostics=dict(access=dict(status='observed',issues=[],ssh=ssh),integrity=dict(issues=[],journal=dict(previous_boot_visible=True,configured_storage='persistent')),updates=dict(issues=[]),listeners=dict(status='within_policy'))
    maintenance=dict(status='available',catalog_status='current',updates=0,security_updates=0,automatic_updates=dict(status='available'),reboot_required=None)
    return dict(machines=[dict(maintenance=maintenance,diagnostics=diagnostics)])


def run(document=None,probe=None,values=None,release=None):
    return observe(diagnostics=document or fixture(),probes=probe or (lambda name:dict(status='unknown')),
                   release=release or dict(ID='debian',VERSION_ID='13'),catalog=controls(),sysctl=lambda key:values.get(key) if values else None)


def item(report,identifier):return next(f for f in report['findings'] if f['id']==identifier)


def test_reference_is_not_certification_and_human_tasks_stay_pending():
    report=run();assert report['reference']['exam']=='CAS-005' and report['certified'] is False and report['compliance_score'] is None
    assert sum(map(len,MANUAL.values()))==24
    assert all(item(report,identifier)['status']=='manual_required' for rows in MANUAL.values() for identifier,*_ in rows)
    assert item(report,'BOOT-01')['status']=='unknown'
    assert all(item(report,c.id)['evidence']['persistence']=='not_tested' for c in controls().controls)


def test_missing_stale_or_partial_observations_never_become_passes():
    data=fixture();data['machines'][0]['maintenance']['catalog_status']='stale'
    data['machines'][0]['diagnostics']['access']['ssh']['match_context_verified']=False
    data['machines'][0]['diagnostics']['listeners']['status']='policy_required'
    report=run(data)
    assert all(item(report,key)['status']=='unknown' for key in ('UPD-01','SSH-01','SSH-02','SSH-03','NET-01','FW-01','MAC-01','DISK-01'))
    data['machines'][0]['maintenance'].update(catalog_status='current',updates=None)
    assert item(run(data),'UPD-01')['status']=='unknown'


def test_bad_ssh_privileges_updates_and_sysctls_are_reported_without_mutating_input():
    data=fixture();data['machines'][0]['diagnostics']['access']['ssh']['values']['permitrootlogin']='yes'
    data['machines'][0]['diagnostics']['access']['issues']=['additional_uid_zero','sudo_nopasswd_observed']
    data['machines'][0]['maintenance'].update(updates=4,security_updates=2,reboot_required=True)
    before=copy.deepcopy(data);values={c.parameter:0 for c in controls().controls};report=run(data,values=values)
    assert data==before
    assert all(item(report,key)['status']=='attention' for key in ('SSH-01','IAM-01','UPD-01','BOOT-01','SG-03-KPTR'))


def test_firewall_apparmor_and_encryption_observation_do_not_certify_policy():
    replies={
     'firewall':dict(status='observed',exit_code=0,text='{"nftables":[{"chain":{"name":"input"}}]}'),
     'apparmor':dict(status='observed',exit_code=0,text='{"profiles":{}}'),
     'disks':dict(status='observed',exit_code=0,text='{"blockdevices":[{"type":"crypt","children":[{"type":"lvm","mountpoints":["/"]}]}]}'),
     'container':dict(status='observed',exit_code=0,text='docker'),
     'time':dict(status='observed',exit_code=0,text='NTPSynchronized=yes\n')}
    report=run(probe=lambda name:replies[name])
    assert all(item(report,key)['status']=='manual_required' for key in ('FW-01','MAC-01','DISK-01'))
    assert item(report,'DISK-01')['evidence']['root_has_crypt_ancestor'] is True and report['container_observed'] is True
    assert item(report,'TIME-01')['status']=='ok_observed'


def test_probe_allowlist_has_no_mutation_or_network_and_denies_arbitrary_command():
    from companies.audit.sectors.debian_security.probes import COMMANDS
    assert set(COMMANDS)=={'firewall','apparmor','disks','container','time'}
    assert not any('sudo' in part or 'http' in part for command in COMMANDS.values() for part in command)
    with pytest.raises(ValueError):Probes()('apt install')


def test_reports_are_private_escape_html_and_preserve_existing_output(tmp_path):
    report=run();report['findings'][0]['title']='<script>alert(1)</script>'
    export(report,tmp_path/'report')
    assert '<script>alert' not in (tmp_path/'report/relatorio.html').read_text()
    assert all(path.stat().st_mode&0o077==0 for path in (tmp_path/'report').iterdir())
    assert json.loads((tmp_path/'report/resultado.json').read_text())['certified'] is False
    with pytest.raises(FileExistsError):export(report,tmp_path/'report')


def test_root_script_delegates_operations_only_when_explicit(monkeypatch):
    import importlib.util
    root=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('security_root',root/'guardian-security.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    calls=[];monkeypatch.setattr(subprocess,'call',lambda command:calls.append(command) or 2)
    assert module.main(['operacao','--state','private-state','aplicar','--approve','hash'])==2
    assert calls==[[sys.executable,str(root/'guardian-ops.py'),'--state','private-state','aplicar','--approve','hash']]


def test_unsupported_system_is_explicit():
    report=run(release=dict(ID='ubuntu',VERSION_ID='24.04'))
    assert report['supported'] is False and item(report,'OS-01')['status']=='unsupported'
