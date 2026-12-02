from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest
from lab.guest_reboot import reboot_guest

A = '11111111-1111-4111-8111-111111111111'
B = '22222222-2222-4222-8222-222222222222'


def reply(text, code=0):
    return SimpleNamespace(stdout=text, returncode=code)


def test_same_boot_is_not_accepted_as_reboot():
    lab = Mock()
    lab.ssh.side_effect = [reply(A), reply(''), reply(A+'\nkernel'), reply(B+'\nkernel')]
    with patch('lab.guest_reboot.time.sleep'):
        result = reboot_guest(lab, {})
    assert result['before'] == A and result['after'] == B
    assert lab.ssh.call_count == 4


def test_refused_reboot_is_not_reported_as_success():
    lab = Mock()
    lab.ssh.side_effect = [reply(A), reply('', 1)]
    with pytest.raises(RuntimeError, match='refused'):
        reboot_guest(lab, {})


def test_deadline_does_not_turn_connectivity_into_a_boot_proof():
    lab = Mock()
    lab.ssh.side_effect = [reply(A), reply('')]
    with pytest.raises(RuntimeError, match='different guest boot ID'):
        reboot_guest(lab, {}, timeout=-1)
