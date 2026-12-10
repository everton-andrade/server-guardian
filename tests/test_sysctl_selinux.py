"""Native-label support must preserve refusal of unknown or custom metadata."""

import os
import subprocess
from types import SimpleNamespace

import pytest

from p2_signed_policy import Denied
from tools import sysctl_selinux as labels

CONTEXT = b"system_u:object_r:system_conf_t:s0"


def test_policy_default_lookup_is_read_only_and_checked(monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout=CONTEXT.decode() + "\n")

    monkeypatch.setattr(labels.subprocess, "run", run)
    assert labels.default_context("/etc/sysctl.d/example.conf") == CONTEXT
    assert calls[0][0] == ["matchpathcon", "-n", "/etc/sysctl.d/example.conf"]
    assert calls[0][1]["check"]


@pytest.mark.parametrize("output", ["", "<<none>>", "bad\ncontext", "bad\x00context"])
def test_invalid_native_context_fails_closed(monkeypatch, output):
    monkeypatch.setattr(labels.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=output))
    with pytest.raises(Denied):
        labels.default_context("/etc/sysctl.d/example.conf")


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.TimeoutExpired("matchpathcon", 5)])
def test_missing_or_blocked_policy_lookup_is_not_permission(monkeypatch, error):
    def run(*args, **kwargs):
        raise error

    monkeypatch.setattr(labels.subprocess, "run", run)
    with pytest.raises(Denied):
        labels.default_context("/etc/sysctl.d/example.conf")


@pytest.mark.parametrize("extra", ["user.note", "system.posix_acl_access", "security.capability"])
def test_selinux_does_not_exempt_other_attributes(monkeypatch, extra):
    monkeypatch.setattr(os, "listxattr", lambda fd: [labels.ATTRIBUTE, extra])
    with pytest.raises(Denied, match="Extended attributes"):
        labels.verify_attributes(10, "/etc/sysctl.d/example.conf")


def test_custom_label_is_not_silently_normalized(monkeypatch):
    monkeypatch.setattr(os, "listxattr", lambda fd: [labels.ATTRIBUTE])
    monkeypatch.setattr(os, "getxattr", lambda *a: b"system_u:object_r:other_t:s0\x00")
    monkeypatch.setattr(labels, "default_context", lambda path: CONTEXT)
    with pytest.raises(Denied, match="Non-default"):
        labels.verify_attributes(10, "/etc/sysctl.d/example.conf")


def test_default_label_accepted_without_rewriting_existing_inode(monkeypatch):
    monkeypatch.setattr(os, "listxattr", lambda fd: [labels.ATTRIBUTE])
    monkeypatch.setattr(os, "getxattr", lambda *a: CONTEXT + b"\x00")
    monkeypatch.setattr(labels, "default_context", lambda path: CONTEXT)
    monkeypatch.setattr(os, "setxattr", lambda *a: pytest.fail("Read must not relabel"))
    labels.verify_attributes(10, "/etc/sysctl.d/example.conf")


def test_temporary_inode_gets_destination_label_before_use(monkeypatch):
    value = [b"system_u:object_r:temporary_t:s0\x00"]
    monkeypatch.setattr(os, "listxattr", lambda fd: [labels.ATTRIBUTE])
    monkeypatch.setattr(os, "getxattr", lambda *a: value[0])
    monkeypatch.setattr(os, "setxattr", lambda fd, name, context: value.__setitem__(0, context))
    monkeypatch.setattr(labels, "default_context", lambda path: CONTEXT)
    labels.label_temporary(10, "/etc/sysctl.d/example.conf")
    assert value[0] == CONTEXT + b"\x00"


def test_label_failure_leaves_original_file_and_no_temporary_file(tmp_path, monkeypatch):
    import persistent_sysctl
    from control_catalog import Catalog

    directory = tmp_path / "etc/sysctl.d"
    directory.mkdir(parents=True)
    config = persistent_sysctl.Configuration(Catalog().controls[0], tmp_path, require_root=False)
    config.path.write_text("original contents\n")

    def fail(*args):
        raise Denied("Cannot label new inode")

    monkeypatch.setattr(persistent_sysctl, "label_temporary", fail)
    with pytest.raises(Denied):
        config.replace({"body": config.body, "mode": 0o644})
    assert config.path.read_text() == "original contents\n"
    assert list(directory.iterdir()) == [config.path]
