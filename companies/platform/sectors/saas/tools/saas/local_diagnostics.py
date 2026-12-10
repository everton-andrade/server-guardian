"""Read-only first diagnostic on one machine, independent of a SaaS account."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'sg-module00-controller-agent-v0.1'))


def document(policy=None,ssh_context=None):
    from sg00.access_diagnostics import observe as access_observe
    from sg00.integrity_diagnostics import observe as integrity_observe
    from .access_review import assess_access,assess_integrity
    from sg00.maintenance import observe
    from sg00.listener_diagnostics import observe as listeners
    from .diagnostic_policy import assess_listeners,assess_updates
    maintenance=observe();ports=listeners()
    access=assess_access(access_observe(context=ssh_context));integrity=assess_integrity(integrity_observe())
    updates=assess_updates(maintenance,policy);assessment=assess_listeners(ports,policy)
    issues=updates['issues'][:]+access['issues']+integrity['issues']
    if assessment['status']!='within_policy':issues.append('listener_'+assessment['status'])
    if maintenance.get('reboot_required') is None:issues.append('reboot_unknown')
    if maintenance.get('reboot_required') is True:issues.append('reboot_pending')
    machine=dict(id='local',name='Esta máquina — diagnóstico somente leitura',group='local',agent_id=None,status='attention' if issues else 'current',last_verified=time.time(),issues=issues,maintenance=maintenance,changes={},
                 diagnostics=dict(access=access,integrity=integrity,role=policy['role'] if policy else 'unspecified',policy_revision=None,updates=updates,listeners=assessment))
    return dict(schema='sg.saas.dashboard.v1',organization_id='Diagnóstico local, sem cadastro SaaS',machines=[machine],pending_operations=[],generated_at=time.time(),
                guidance='Não houve ativação de atualizações, alteração de firewall, reinício ou elevação de privilégio. O resultado não é evidência assinada de um Agent nem prova de exposição externa.')


def main():
    from .models import SaaSError
    from .diagnostic_policy import validate
    from .reports import export
    from .cli_operations import present
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ssh-context',type=Path)
    parser.add_argument('--policy',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--json',action='store_true')
    args=parser.parse_args()
    try:
        policy=None
        if args.policy:
            if args.policy.stat().st_size>16000:raise ValueError('Policy too large')
            policy=validate(json.loads(args.policy.read_text()))
        context=None
        if args.ssh_context:
            if args.ssh_context.stat().st_size>2048:raise ValueError('SSH context too large')
            from sg00.access_diagnostics import validate_context
            context=validate_context(json.loads(args.ssh_context.read_text()))
        result=document(policy,context)
        if args.output:result=dict(document=result,export=export(result,args.output))
        if args.json:print(json.dumps(result,ensure_ascii=False))
        else:present(result,'dashboard')
        return 0
    except (OSError,ValueError,SaaSError):
        print('Não foi possível gerar o diagnóstico. Confira a política, permissões e escolha uma pasta de saída nova.',file=sys.stderr)
        return 1
