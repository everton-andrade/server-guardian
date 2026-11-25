"""Regression tests: operational error detail never suppresses errors."""
from sg00_lynis_apt_install import InstallRejected
from sg00_lynis_executor import _failure_result


def test_install_rejected_includes_bounded_detail() -> None:
    result = _failure_result(InstallRejected('Unapproved APT source for lynis'))
    assert result['status'] == 'failed'
    assert result['error'] == 'InstallRejected'
    assert result['detail'] == 'Unapproved APT source for lynis'


def test_long_detail_is_bounded() -> None:
    result = _failure_result(InstallRejected('x' * 10_000))
    assert len(result['detail']) == 240


def test_unexpected_error_does_not_leak_detail() -> None:
    result = _failure_result(RuntimeError('sensitive detail'))
    assert result['error'] == 'RuntimeError'
    assert 'detail' not in result
