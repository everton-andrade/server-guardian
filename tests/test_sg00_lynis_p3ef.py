"""Staged P3E provenance and P3F artifact transport tests."""
from __future__ import annotations

import base64
from pathlib import Path
from uuid import uuid4

import pytest

from sg00_lynis_provenance import ProvenanceDenied, verify_candidate
from sg00_lynis_artifact_chunks import (
    ArtifactDenied, manifest, read_chunk, verify_assembled,
)


POLICY = '''lynis:
  Installed: (none)
  Candidate: 3.0.9-1
  Version table:
     3.0.9-1 500
        500 http://archive.ubuntu.com/ubuntu jammy/universe amd64 Packages
            release v=22.04,o=Ubuntu,a=jammy,n=jammy,l=Ubuntu,c=universe,b=amd64
        100 /var/lib/dpkg/status
'''


def test_unknown_package_source() -> None:
    assert verify_candidate(POLICY, "ubuntu", "jammy").component == "universe"


def test_provenance_official_main() -> None:
    policy = POLICY.replace("/universe", "/main").replace("c=universe", "c=main")
    candidate = verify_candidate(policy, "ubuntu", "jammy")
    assert candidate.version == "3.0.9-1"


@pytest.mark.parametrize("changed", [
    "http://evil.example/ubuntu", "https://archive.ubuntu.com.evil/ubuntu",
])
def test_provenance_rejects_host_spoof(changed: str) -> None:
    policy = POLICY.replace("/universe", "/main").replace("c=universe", "c=main")
    with pytest.raises(ProvenanceDenied):
        verify_candidate(policy.replace("http://archive.ubuntu.com/ubuntu", changed), "ubuntu", "jammy")


def test_provenance_rejects_suite() -> None:
    policy = POLICY.replace("/universe", "/main").replace("c=universe", "c=main")
    with pytest.raises(ProvenanceDenied):
        verify_candidate(policy, "ubuntu", "noble")


def test_provenance_rejects_mirror() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(POLICY.replace("/universe", "/main").replace("c=universe", "c=main").replace("o=Ubuntu", "o=Evil"), "ubuntu", "jammy")


def fixture(tmp_path: Path, payload: bytes) -> tuple[Path, str]:
    root = tmp_path / "evidence"
    root.mkdir(mode=0o700)
    execution_id = str(uuid4())
    directory = root / execution_id
    directory.mkdir(mode=0o700)
    artifact = directory / "lynis-report.dat"
    artifact.write_bytes(payload)
    artifact.chmod(0o600)
    return root, execution_id


def test_artifact_roundtrip(tmp_path: Path) -> None:
    payload = b"hardening_index=61\n" * 300
    root, eid = fixture(tmp_path, payload)
    declaration = manifest(root, eid, "lynis-report.dat")
    blocks = [read_chunk(root, eid, "lynis-report.dat", i,
                         declaration["sha256"], declaration["size"])
              for i in range(declaration["chunks"])]
    assert verify_assembled(blocks, declaration) == payload


def test_artifact_rejects_symlink(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"hello")
    artifact = root / eid / "lynis-report.dat"
    artifact.unlink()
    artifact.symlink_to("/etc/passwd")
    with pytest.raises(OSError):
        manifest(root, eid, "lynis-report.dat")


def test_artifact_rejects_bad_name(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"hello")
    with pytest.raises(ArtifactDenied):
        manifest(root, eid, "../../etc/passwd")


def test_artifact_rejects_tamper(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"first")
    declaration = manifest(root, eid, "lynis-report.dat")
    block = read_chunk(root, eid, "lynis-report.dat", 0,
                       declaration["sha256"], declaration["size"])
    block["data_base64"] = base64.b64encode(b"other").decode("ascii")
    with pytest.raises(ArtifactDenied):
        verify_assembled([block], declaration)


def test_artifact_rejects_reordered(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"a" * 5000)
    declaration = manifest(root, eid, "lynis-report.dat")
    blocks = [read_chunk(root, eid, "lynis-report.dat", i,
                         declaration["sha256"], declaration["size"])
              for i in range(declaration["chunks"])]
    with pytest.raises(ArtifactDenied):
        verify_assembled(blocks[::-1], declaration)


def test_artifact_rejects_changed_size(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"first")
    declaration = manifest(root, eid, "lynis-report.dat")
    (root / eid / "lynis-report.dat").write_bytes(b"modified")
    with pytest.raises(ArtifactDenied):
        read_chunk(root, eid, "lynis-report.dat", 0,
                   declaration["sha256"], declaration["size"])


def test_artifact_rejects_invalid_index(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"first")
    declaration = manifest(root, eid, "lynis-report.dat")
    with pytest.raises(ArtifactDenied):
        read_chunk(root, eid, "lynis-report.dat", True,
                   declaration["sha256"], declaration["size"])


def test_artifact_rejects_digest_mismatch_same_size(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"first")
    declaration = manifest(root, eid, "lynis-report.dat")
    artifact = root / eid / "lynis-report.dat"
    artifact.write_bytes(b"other")
    block = read_chunk(root, eid, "lynis-report.dat", 0,
                       declaration["sha256"], declaration["size"])
    with pytest.raises(ArtifactDenied):
        verify_assembled([block], declaration)


def test_artifact_rejects_corrupted_encoding(tmp_path: Path) -> None:
    root, eid = fixture(tmp_path, b"first")
    declaration = manifest(root, eid, "lynis-report.dat")
    block = read_chunk(root, eid, "lynis-report.dat", 0,
                       declaration["sha256"], declaration["size"])
    block["data_base64"] = "!invalid!"
    with pytest.raises(ArtifactDenied):
        verify_assembled([block], declaration)
