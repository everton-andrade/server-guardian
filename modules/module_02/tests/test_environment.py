"""Isolated tests for the execution-environment collectors."""

from pathlib import Path

import pytest

from modules.module_02.environment import (
    collect_environment,
    parse_cpu_count,
    parse_memory_kib,
    parse_mountinfo,
)


def test_cpu_unique_identifiers() -> None:
    assert parse_cpu_count("processor : 0\nprocessor : 2\nprocessor : 2\n") == 2


def test_cpu_missing() -> None:
    assert parse_cpu_count("model name : test\n") is None


def test_cpu_corrupt() -> None:
    with pytest.raises(ValueError):
        parse_cpu_count("processor : malicious\n")


def test_memory() -> None:
    assert parse_memory_kib("MemTotal:       1024 kB\n") == 1024


def test_memory_duplicate() -> None:
    with pytest.raises(ValueError):
        parse_memory_kib("MemTotal: 1 kB\nMemTotal: 2 kB\n")


def test_memory_bad_unit() -> None:
    with pytest.raises(ValueError):
        parse_memory_kib("MemTotal: 1024 MB\n")


def test_mounts() -> None:
    result = parse_mountinfo("42 21 0:40 / /etc\\040data rw - ext4 /dev/sda1 rw\n")
    assert result[0]["mount_point"] == "/etc data"
    assert result[0]["filesystem"] == "ext4"


def test_bad_mounts() -> None:
    with pytest.raises(ValueError):
        parse_mountinfo("not a mount\n")


def test_fixture(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    sys = tmp_path / "sys"
    (proc / "self").mkdir(parents=True)
    (sys / "class" / "dmi" / "id").mkdir(parents=True)
    (proc / "cpuinfo").write_text("processor : 0\nprocessor : 1\n")
    (proc / "meminfo").write_text("MemTotal: 4096 kB\n")
    (proc / "self" / "mountinfo").write_text("1 0 0:1 / / rw - ext4 /dev/vda1 rw\n")
    (sys / "class" / "dmi" / "id" / "product_name").write_text("KVM\n")
    data = collect_environment(proc, sys)
    assert data["complete"] is True
    assert data["observations"]["virtualization"]["value"]["kind"] == "kvm"


def test_absent_files_are_not_invented(tmp_path: Path) -> None:
    data = collect_environment(tmp_path / "missing", tmp_path / "absent")
    assert data["complete"] is False
    assert data["observations"]["memory_total_kib"]["status"] == "unavailable"
    assert data["observations"]["virtualization"]["value"] is None


def test_invalid_roots() -> None:
    with pytest.raises(TypeError):
        collect_environment("/proc")  # type: ignore[arg-type]


def test_oversized_input(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "cpuinfo").write_text("x" * 1_048_577)
    data = collect_environment(proc, tmp_path / "sys")
    assert data["observations"]["cpu_logical_count"]["status"] == "error"
