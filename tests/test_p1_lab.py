"""P1 controls stay isolated from existing Controller-Agent interfaces."""
from pathlib import Path


def test_p1_agent_script_has_forced_command():
    path = Path(__file__).resolve().parents[1] / 'provisioning/05-p1-agent.sh'
    data = path.read_text()
    assert 'restrict,command=' in data
    assert 'SSH_ORIGINAL_COMMAND' in data
    assert '--no-new-privs' in data
    assert 'useradd --system' in data
    assert 'sudoers' not in data


def test_p1_does_not_change_vagrantfile():
    path = Path(__file__).resolve().parents[1] / 'Vagrantfile'
    data = path.read_text()
    assert '05-p1-agent.sh' not in data
