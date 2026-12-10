"""Regression checks for P1 installer and verifier alignment."""
from pathlib import Path
from holding.layout import implementation

ROOT = Path(__file__).resolve().parents[1]


def test_installer_pins_root_ssh_permissions():
    script = (ROOT / "provisioning/05-p1-agent.sh").read_text()
    assert 'install -d -o root -g root -m 0755 "$HOME_DIR/.ssh"' in script
    assert 'chmod 0644 "$HOME_DIR/.ssh/authorized_keys.tmp"' in script
    assert 'runuser -u "$USER_NAME" -- test ! -w "$protected_path"' in script


def test_controller_public_key_copied_to_root_directory():
    script = (ROOT / "provisioning/05-p1-agent.sh").read_text()
    assert 'readonly CONTROLLER=/opt/server-guardian/controller-public.json' in script
    assert 'install -o root -g root -m 0644 "$CONTROLLER_SOURCE" "$CONTROLLER"' in script
    assert '--controller-public "$CONTROLLER"' in script


def test_verifier_matches_installer():
    script = implementation(ROOT / "tools/p1_lab.py").read_text()
    assert '"root:root:755", "root:root:755", "root:root:644"' in script
    assert '"sgagent:sgagent:700"' in script
    assert '"sgagent:sgagent:600"' in script
    assert 'sudo runuser -u sgagent -- test ! -w ' in script
