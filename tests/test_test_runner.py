from tools.test_runner import select, GUARDS


def test_unknown_or_empty_scope_never_silently_reduces_tests():
    assert select([])[0] == []
    assert select(["tools/application_probe.py", "unknown.py"])[0] == []
    assert select(["tools/application_probe.py"], full=True)[0] == []


def test_curated_scope_keeps_security_and_downstream_tests():
    tests, _ = select(["tools/application_probe.py"])
    assert set(GUARDS) <= set(tests)
    assert "tests/test_application_probe.py" in tests
    assert "tests/test_control_plans.py" in tests
    assert "tests/test_persistent_sysctl.py" in tests
