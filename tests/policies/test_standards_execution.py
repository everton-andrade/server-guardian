import json
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import pytest
from companies.platform.sectors.standards import execution as e
from companies.platform.sectors.standards.policy import template
from companies.platform.sectors.standards.storage import directory,write,read

NOW=datetime(2026,12,10,12,tzinfo=timezone.utc)


def workspace(tmp_path):
    root=directory(tmp_path/'private');write(root/'group.json',{})
    p=template();p['accepted_impacts']=['kernel_diagnostics']
    p['maintenance_window']=dict(timezone='UTC',days=[3],start='11:00',end='13:00')
    e.attach(root,p)
    from companies.platform import controls
    plan=dict(plan_hash='backend-approved-hash',control=controls().lookup('SG-03-KPTR').declaration)
    write(root/'plan.json',plan);return root,plan


def test_guard_binds_policy_plan_and_window_but_preserves_original_backend(tmp_path):
    root,plan=workspace(tmp_path);binding=e.bind(root,'SG-03-KPTR',NOW)
    e.guard_apply(root,plan['plan_hash'],binding['approval_hash'],NOW)
    from operator_flow import Workflow
    with patch.object(e,'now_utc',return_value=NOW),patch('operator_flow.run_plan',return_value={'status':'completed'}) as backend:
        with pytest.raises(ValueError):Workflow(root).apply(plan['plan_hash'])
        backend.assert_not_called()
        assert Workflow(root).apply(plan['plan_hash'],policy_approval=binding['approval_hash'])['status']=='completed'
        backend.assert_called_once()


@pytest.mark.parametrize('change',['policy','plan','expired','window','wrong_approval'])
def test_stale_or_invalid_approval_never_calls_backend(tmp_path,change):
    root,plan=workspace(tmp_path);binding=e.bind(root,'SG-03-KPTR',NOW);now=NOW;approval=binding['approval_hash']
    if change=='policy':
        p=read(root/e.POLICY);p['role']='workstation';(root/e.POLICY).write_text(json.dumps(p))
    elif change=='plan':(root/'plan.json').write_text(json.dumps(plan)+' ')
    elif change=='expired':now=NOW+timedelta(minutes=15)
    elif change=='window':
        p=read(root/e.POLICY);p['maintenance_window']['days']=[0];(root/e.POLICY).write_text(json.dumps(p))
        # Rebind a valid plan review outside the execution window.
        (root/e.BINDING).unlink();binding=e.bind(root,'SG-03-KPTR',NOW);approval=binding['approval_hash']
    else:approval='wrong'
    from operator_flow import Workflow
    with patch.object(e,'now_utc',return_value=now),patch('operator_flow.run_plan') as backend:
        with pytest.raises(ValueError):Workflow(root).apply(plan['plan_hash'],policy_approval=approval)
        backend.assert_not_called()


def test_disallowed_control_stops_before_audit_and_recovery_is_not_policy_gated(tmp_path):
    root,_=workspace(tmp_path)
    from operator_flow import Workflow
    flow=Workflow(root)
    with patch.object(flow,'audit') as audit:
        with pytest.raises(ValueError):flow.plan('SG-03-HARDLINKS')
        audit.assert_not_called()
    # A broken/expired policy cannot prevent the pre-existing recovery path.
    (root/e.POLICY).write_text('{}')
    with patch.object(flow,'_recover') as recover,patch.object(flow,'verify',return_value={'status':'restored'}):
        assert flow.recover(True)['status']=='restored';recover.assert_called_once_with(True)


def test_binding_refuses_mismatched_control_and_attach_never_overwrites(tmp_path):
    root,_=workspace(tmp_path)
    with pytest.raises(ValueError):e.bind(root,'SG-03-DMESG',NOW)
    with pytest.raises(FileExistsError):e.attach(root,template())
