"""A missing transient unit or old output must not become a new QA approval."""

import pytest
from lab.fresh_install_acceptance import completed, create_output


@pytest.mark.parametrize("code,expected", [("", False), ("0", True)])
def test_only_explicit_zero_is_completion(code, expected):
    assert completed(code) is expected


@pytest.mark.parametrize("code", ["100", "invalid"])
def test_failed_or_invalid_exit_never_passes(code):
    with pytest.raises(RuntimeError):
        completed(code)


def test_new_qualification_refuses_existing_output(tmp_path):
    path = tmp_path / "run"
    create_output(path)
    with pytest.raises(FileExistsError):
        create_output(path)
