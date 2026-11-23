import pytest

from artifact_sign import attest, check
from sg00.identity import identity_create


def test_signed_release_detects_changed_bytes(tmp_path):
    state=tmp_path/"release"
    public=identity_create(state,"controller")
    artifact=tmp_path/"release.zip"
    artifact.write_bytes(b"approved revision")
    receipt=attest(artifact,state,"revision")
    check(artifact,receipt,public)
    artifact.write_bytes(b"changed revision")
    with pytest.raises(ValueError):
        check(artifact,receipt,public)
