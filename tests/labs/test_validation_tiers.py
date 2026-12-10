import json
from types import SimpleNamespace
import pytest
from companies.labs.sectors.validation.tiers import run,TIERS


def test_blocks_are_sequential_continue_errors_and_do_not_claim_native_acceptance(tmp_path):
    calls=[]
    def execute(command,**kwargs):
        battery=command[command.index('--battery')+1];calls.append(battery)
        output=tmp_path/'out'/(str(len(calls))+'-'+battery);output.mkdir()
        status='failed_or_inconclusive' if len(calls)==1 else 'passed'
        (output/'summary.json').write_text(json.dumps(dict(status=status,counts={'passed':1,'failed':int(len(calls)==1)})))
        return SimpleNamespace(returncode=int(len(calls)==1))
    result=run('blocks',tmp_path/'out',execute=execute)
    assert calls==TIERS['blocks'] and result['status']=='failed_or_inconclusive'
    assert result['native_reboot_qualification'] is False and result['sequential'] is True
    with pytest.raises(FileExistsError):run('blocks',tmp_path/'out',execute=execute)


def test_intense_preserves_existing_full_runner_and_missing_summary_is_error(tmp_path):
    calls=[]
    result=run('intense',tmp_path/'out',execute=lambda command,**kwargs:calls.append(command) or SimpleNamespace(returncode=1))
    assert calls[0][calls[0].index('--battery')+1]=='full'
    assert result['results'][0]['status']=='error'
