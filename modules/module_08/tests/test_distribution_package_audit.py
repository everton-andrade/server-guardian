"""C03-P1 distribution-readiness guardrails."""
from __future__ import annotations

from pathlib import Path

import pytest

from modules.module_08.distribution.package_audit import audit_distribution


def test_safe_staged_directory(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("Server Guardian public package\n")
    assert audit_distribution(tmp_path).passed


@pytest.mark.parametrize("name", [
    "issuer", ".git", ".controller-venv", "private", "secrets",
    "activation-state", "server-guardian-license-issuer",
])
def test_private_directories_denied(tmp_path: Path, name: str) -> None:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "secret.txt").write_text("secret")
    assert not audit_distribution(tmp_path).passed


@pytest.mark.parametrize("name", ["signing.key", "state.sqlite", "cert.p12", "backup.pem"])
def test_secret_or_state_extensions_denied(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("irrelevant")
    assert not audit_distribution(tmp_path).passed


def test_private_key_body_denied(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_bytes(b"-----BEGIN PRIVATE KEY-----\nsecret\n")
    assert not audit_distribution(tmp_path).passed


def test_symlink_file_denied(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_text("safe")
    (tmp_path / "link").symlink_to(target)
    assert not audit_distribution(tmp_path).passed


def test_symlink_directory_denied(tmp_path: Path) -> None:
    target = tmp_path / "actual"
    target.mkdir()
    (tmp_path / "linked").symlink_to(target, target_is_directory=True)
    assert not audit_distribution(tmp_path).passed


def test_nonexistent_root_denied(tmp_path: Path) -> None:
    assert not audit_distribution(tmp_path / "missing").passed


def test_no_changes_to_staged_artifacts(tmp_path: Path) -> None:
    artifact = tmp_path / "README.md"
    artifact.write_bytes(b"public content\n")
    assert audit_distribution(tmp_path).passed
    assert artifact.read_bytes() == b"public content\n"
