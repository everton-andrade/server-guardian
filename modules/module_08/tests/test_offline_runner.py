"""Regression tests for the offline socket guard."""

from __future__ import annotations

import socket

import pytest

from modules.module_08.distribution.offline_test_runner import _BlockedSocket


def test_guard_preserves_connect_patch_target(monkeypatch: pytest.MonkeyPatch) -> None:
    """Existing tests can monkeypatch socket.socket.connect without AttributeError."""
    with monkeypatch.context() as patcher:
        patcher.setattr(socket, "socket", _BlockedSocket)
        patcher.setattr(socket.socket, "connect", lambda *args: None)
        with pytest.raises(RuntimeError, match="SG08_OFFLINE_NETWORK_ATTEMPT"):
            socket.socket()


def test_guard_does_not_mutate_original_socket_class() -> None:
    """The runner's guard must not replace the real socket implementation."""
    assert _BlockedSocket is not socket.socket
    assert issubclass(_BlockedSocket, socket.socket)
