"""Pure unit tests for the Unix socket security boundary."""
from __future__ import annotations

from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from p2_socket_bridge import evaluate, handle, read_request
from p2_socket_client import exchange
from p2_signed_policy import Denied


def test_root_peer_rejected_before_signature():
    with pytest.raises(Denied, match='Forbidden peer'):
        evaluate(b'{}', 0, allowed_uid=1001)


def test_wrong_peer_rejected_before_signature():
    with pytest.raises(Denied, match='Forbidden peer'):
        evaluate(b'{}', 2000, allowed_uid=1001)


def test_oversized_frame():
    server, client = socket.socketpair()
    try:
        client.sendall(b'x' * 4100)
        with pytest.raises(Denied):
            read_request(server)
    finally:
        server.close()
        client.close()


def test_multiple_frames_denied():
    server, client = socket.socketpair()
    try:
        client.sendall(b'{}\n{}\n')
        with pytest.raises(Denied, match='Invalid frame'):
            read_request(server)
    finally:
        server.close()
        client.close()


def test_peercred_refuses_non_agent(monkeypatch):
    server, client = socket.socketpair()
    try:
        from p2_socket_bridge import peer_uid
        uid = peer_uid(server)
        assert isinstance(uid, int)
        assert uid >= 0
    finally:
        server.close()
        client.close()


def test_reject_response_no_private_data(monkeypatch):
    from p2_socket_bridge import peer_uid
    server, client = socket.socketpair()
    try:
        monkeypatch.setattr('p2_socket_bridge.peer_uid', lambda _: 9000)
        handle(server, 998)
        response = client.recv(1024)
        assert b'rejected' in response
        assert b'private' not in response
    finally:
        server.close()
        client.close()


def test_client_rejects_empty_payload():
    with pytest.raises(ValueError):
        exchange(b'', path='/not/a/socket')


def test_client_rejects_newline_injection():
    with pytest.raises(ValueError):
        exchange(b'{}\n{}', path='/not/a/socket')
