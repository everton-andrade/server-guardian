"""Desktop consoles are opt-in and must stay local to the lab computer."""

from contextlib import nullcontext

import pytest

from lab import manage


def test_existing_headless_vm_does_not_gain_a_graphical_listener(tmp_path):
    assert manage.desktop_arguments(dict(name="server"), tmp_path) == []


@pytest.mark.parametrize("port", [True, "5937", 5900, 6000, 8080, -1])
def test_invalid_or_reserved_desktop_listener_is_refused(tmp_path, port):
    with pytest.raises(ValueError, match="desktop_vnc_port"):
        manage.desktop_arguments(dict(name="desktop", desktop_vnc_port=port), tmp_path)


def test_console_binds_loopback_and_keeps_monitor_and_audio_under_private_root(tmp_path, monkeypatch):
    binds = []

    class Listener:
        def bind(self, address):
            binds.append(address)

    monkeypatch.setattr(manage.socket, "socket", lambda: nullcontext(Listener()))
    arguments = manage.desktop_arguments(dict(name="desktop", desktop_vnc_port=5937), tmp_path)
    assert binds == [("127.0.0.1", 5937)]
    assert arguments[arguments.index("-vnc") + 1] == "127.0.0.1:37"
    assert "0.0.0.0" not in " ".join(arguments)
    assert str(tmp_path / "desktop.qmp") in " ".join(arguments)
    assert str(tmp_path / "desktop-audio.wav") in " ".join(arguments)


def test_unknown_video_backend_is_refused(tmp_path):
    with pytest.raises(ValueError, match='desktop_vga'):
        manage.desktop_arguments(dict(name='desktop', desktop_vnc_port=5937, desktop_vga='remote'), tmp_path)


def test_console_releases_modifiers_when_hold_is_interrupted(monkeypatch):
    from lab.desktop_console import Console
    calls = []
    console = Console.__new__(Console)
    console.execute = lambda command, arguments: calls.append((command, arguments))

    def interrupted_hold(_):
        raise RuntimeError('Interrupted while a modifier is down')

    monkeypatch.setattr('lab.desktop_console.time.sleep', interrupted_hold)
    with pytest.raises(RuntimeError, match='Interrupted'):
        console.keys('ctrl', 's')
    assert [e['data']['key']['data'] for e in calls[-1][1]['events']] == ['s', 'ctrl']
    assert all(e['data']['down'] is False for e in calls[-1][1]['events'])
