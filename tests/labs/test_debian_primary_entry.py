"""The public launcher must keep VM-only hardening out of the default user flow."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "guardian-iniciar.sh"


def call(script, *args):
    return subprocess.run(["bash", str(script), *args], cwd="/tmp", capture_output=True, text=True)


def test_default_opens_operator_menu():
    p = subprocess.run(["bash", str(ENTRY)], input="0\n", cwd="/tmp", capture_output=True, text=True)
    assert p.returncode == 0
    assert "Conferir meu computador" in p.stdout


def test_campaign_help_reaches_existing_executor():
    p = call(ENTRY, "--campanha", "--help")
    assert p.returncode == 0
    assert "preparar,executar,verificar" in p.stdout


def test_desktop_rollback_directs_operator_to_external_checkpoint():
    p = call(ENTRY, "--laboratorio", "xfce", "restaurar")
    assert p.returncode == 2
    assert "checkpoint" in p.stderr


def test_compatibility_wrapper_requires_lab_flag():
    old = ROOT / "companies/labs/sectors/validation/debian13/paridade-desktop.sh"
    assert call(old).returncode != 0
    assert call(old, "--lab", "extra").returncode != 0
