"""Documented CLI and generated timer commands accept options between groups on Python3.10+."""
import shlex
import pytest
from event_monitor import main, units

@pytest.mark.parametrize('layout',['options_first','groups_first','interleaved','systemd_command'])
def test_controller_groups_argument_order(tmp_path,monkeypatch,capsys,layout):
    groups=[tmp_path/'group one.json',tmp_path/'group-two.json'];journal=tmp_path/'journal.sqlite';calls=[]
    def collect(group,passed_journal,action):
        calls.append((group,passed_journal,action))
        return {},True
    monkeypatch.setattr('fleet_service.fleet_document',collect)
    if layout=='options_first':argv=['controller-once','--journal',str(journal),*map(str,groups)]
    elif layout=='groups_first':argv=['controller-once',*map(str,groups),'--journal',str(journal)]
    elif layout=='interleaved':argv=['--journal',str(journal),'controller-once',str(groups[0]),'--format','json',str(groups[1])]
    else:
        service,_=units('controller',tmp_path,groups,journal)
        line=next(line for line in service.splitlines() if line.startswith('ExecStart='))
        argv=shlex.split(line.removeprefix('ExecStart='))[2:]
    assert main(argv)==0
    assert calls==[(g,journal,'collect') for g in groups]


def test_unknown_event_option_still_rejected(monkeypatch):
    def no_dispatch(*args):raise AssertionError('Invalid arguments reached collection')
    monkeypatch.setattr('fleet_service.fleet_document',no_dispatch)
    with pytest.raises(SystemExit) as exc:main(['controller-once','--unknown-option','group.json'])
    assert exc.value.code==2
