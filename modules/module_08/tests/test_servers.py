"""SG08 server-seat registry acceptance and adversarial tests."""

from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pytest

from modules.module_08.activation import get_or_create_installation_id, import_activation
from modules.module_08.servers import (
    RegistryStatus, list_registered_servers, register_server, remove_server,
)
from modules.module_08.validation import PolicyStatus

from .test_activation import _activation, _license

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _environment(tmp_path: Path) -> tuple[Path, bytes, dict[str, bytes], Path, Path, str]:
    doc, keys, private = _license()
    identity = tmp_path / "identity"
    installation = get_or_create_installation_id(identity)
    activation_path = tmp_path / "activation"
    assert import_activation(doc, _activation(private, installation), keys,
                             identity, activation_path).activated
    return tmp_path / "seats.sqlite", doc, keys, identity, activation_path, installation


def _add(env: tuple, name: str = "server-a", *, now: datetime = NOW,
         operation: str = "hardening"):
    db, doc, keys, identity, activation, _ = env
    return register_server(db, doc, keys, identity, activation,
                           server_id=name, operation=operation, now=now)


def test_register_idempotent_and_list(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    again = _add(env)
    assert again.status is RegistryStatus.ALREADY_REGISTERED
    assert again.active_count == 1
    assert not again.operation_permitted
    db, _, _, _, _, installation = env
    assert list_registered_servers(db, license_id="activation-test-license",
                                   installation_id=installation) == ("server-a",)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM events").fetchone()[0] == 1
    assert db.stat().st_mode & 0o777 == 0o600


def test_limit_and_no_overbooking(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    result = _add(env, "server-b")
    assert result.status is RegistryStatus.POLICY_REJECTED
    assert result.policy_status is PolicyStatus.SERVER_LIMIT_EXCEEDED
    assert result.active_count == 1


def test_remove_preserves_audit_then_reclaim(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    db, _, _, _, _, installation = env
    assert _add(env).status is RegistryStatus.REGISTERED
    kwargs = dict(license_id="activation-test-license", installation_id=installation,
                  server_id="server-a")
    assert remove_server(db, **kwargs).status is RegistryStatus.REMOVED
    assert remove_server(db, **kwargs).status is RegistryStatus.ALREADY_REMOVED
    assert _add(env, "server-b").status is RegistryStatus.REGISTERED
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM events").fetchone()[0] == 3
        assert conn.execute("SELECT active FROM seats WHERE server_id='server-a'").fetchone()[0] == 0


def test_readd_removed_server(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    db, _, _, _, _, installation = env
    assert _add(env).status is RegistryStatus.REGISTERED
    remove_server(db, license_id="activation-test-license",
                  installation_id=installation, server_id="server-a")
    assert _add(env).status is RegistryStatus.REGISTERED


def test_expiration_prevents_admission_but_not_removal(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    assert _add(env, now=datetime(2027, 1, 1, tzinfo=timezone.utc)).policy_status is PolicyStatus.EXPIRED
    db, _, _, _, _, installation = env
    assert remove_server(db, license_id="activation-test-license",
                         installation_id=installation, server_id="server-a").status is RegistryStatus.REMOVED


def test_invalid_activation_never_mutates(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    db, doc, keys, identity, activation, _ = env
    activation.write_bytes(b"{}")
    result = register_server(db, doc, keys, identity, activation,
                             server_id="server-a", now=NOW)
    assert result.status is RegistryStatus.INVALID_ACTIVATION
    assert not db.exists()


def test_wrong_installation_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    db, _, _, _, _, installation = env
    assert _add(env).status is RegistryStatus.REGISTERED
    assert remove_server(db, license_id="activation-test-license",
                         installation_id="sg08-" + "0" * 32,
                         server_id="server-a").status is RegistryStatus.STORAGE_ERROR
    assert list_registered_servers(db, license_id="activation-test-license",
                                   installation_id=installation) == ("server-a",)


def test_bad_server_id(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env, "bad\nname").status is RegistryStatus.INVALID_REQUEST
    assert remove_server(env[0], license_id="activation-test-license",
                         installation_id=env[5], server_id="bad\nname").status is RegistryStatus.INVALID_REQUEST


def test_missing_feature(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    result = _add(env, operation="advanced_reports")
    assert result.status is RegistryStatus.POLICY_REJECTED
    assert result.policy_status is PolicyStatus.FEATURE_NOT_LICENSED


def test_invalid_clock(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env, now=datetime(2026, 6, 1)).status is RegistryStatus.INVALID_REQUEST


def test_symlink_database_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    target = tmp_path / "target"
    target.write_text("valuable")
    env[0].symlink_to(target)
    assert _add(env).status is RegistryStatus.STORAGE_ERROR
    assert target.read_text() == "valuable"


def test_hardlink_database_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    os.link(env[0], tmp_path / "copy")
    assert _add(env).status is RegistryStatus.STORAGE_ERROR


def test_public_database_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    env[0].chmod(0o644)
    assert _add(env).status is RegistryStatus.STORAGE_ERROR


def test_public_parent_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    other = tmp_path / "public"
    other.mkdir(mode=0o755)
    other.chmod(0o755)
    assert register_server(other / "db", env[1], env[2], env[3], env[4],
                           server_id="server-a", now=NOW).status is RegistryStatus.STORAGE_ERROR


def test_concurrent_seat_admission_no_overbooking(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda name: _add(env, name), ["server-a", "server-b"]))
    assert sorted(result.status.value for result in results) == ["policy_rejected", "registered"]
    with sqlite3.connect(env[0]) as conn:
        assert conn.execute("SELECT count(*) FROM seats WHERE active=1").fetchone()[0] == 1


def test_corrupt_database_rejected(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    env[0].write_bytes(b"not a sqlite database")
    assert _add(env).status is RegistryStatus.STORAGE_ERROR


def test_scope_is_sticky(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    assert _add(env).status is RegistryStatus.REGISTERED
    assert remove_server(env[0], license_id="other-license-123",
                         installation_id=env[5], server_id="server-a").status is RegistryStatus.STORAGE_ERROR


def test_no_ssh_or_modification_to_external_servers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _environment(tmp_path)
    import subprocess
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("external process invoked")
    monkeypatch.setattr(subprocess, "run", forbidden)
    assert _add(env).status is RegistryStatus.REGISTERED
