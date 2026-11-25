"""Block composition must preserve approval boundaries and explicit UX impact."""

import json
from types import SimpleNamespace
import pytest
from block_catalog import BlockCatalog, DIRECTORY
from lab.private_journal import save


def custom(tmp_path, change):
    data = json.loads(DIRECTORY.read_text())
    change(data["blocks"])
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data))
    return path


def test_overlapping_blocks_produce_one_action_per_resource():
    selection = BlockCatalog().select(
        ["kernel-completo", "kernel-diagnostico", "kernel-completo"]
    )
    assert len(selection.controls) == 5
    assert len({c.declaration["resource"] for c in selection.controls}) == 5
    assert selection.document()["executable"]
    assert selection.document()["atomic_bundle"] is False


def test_password_effects_are_explicit_and_not_executable():
    catalog = BlockCatalog()
    assert catalog.blocks["senhas"]["impact"] == "direto_usuario"
    result = catalog.select(["senhas"]).document()
    assert result["blocked"] == ["senhas"]
    assert not result["executable"]
    with pytest.raises(ValueError, match="excluded"):
        catalog.select(["senhas"], avoid=["senhas"])


def test_dependency_effects_cannot_bypass_filter():
    with pytest.raises(ValueError, match="excluded"):
        BlockCatalog().select(["kernel-completo"], avoid=["diagnostico"])


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b.append(dict(b[0])),
        lambda b: b[0].update(requires=["not-present"]),
        lambda b: b[0].update(requires=["kernel-completo"]),
        lambda b: b[0].update(effects=[]),
        lambda b: b[0].update(command="id"),
        lambda b: b[0].update(controls=["unapproved-control"]),
    ],
)
def test_invalid_catalog_cannot_define_new_execution(tmp_path, change):
    with pytest.raises(ValueError):
        BlockCatalog(custom(tmp_path, change))


def test_resource_conflict_not_silently_deduplicated():
    catalog = BlockCatalog()
    original = catalog.controls.lookup

    def conflict(cid):
        control = original(cid)
        declaration = dict(control.declaration, resource="same-resource")
        return SimpleNamespace(id=cid, declaration=declaration)

    catalog.controls = SimpleNamespace(lookup=conflict)
    with pytest.raises(ValueError, match="Conflicting"):
        catalog.select(["kernel-completo"])


def test_atomic_journal_replacement_preserves_private_mode(tmp_path):
    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    save(directory, dict(phase="prepared"))
    save(directory, dict(phase="restored", event="new events are not backed up"))
    target = directory / "journal.json"
    assert json.loads(target.read_text())["phase"] == "restored"
    assert target.stat().st_mode & 0o777 == 0o600
    assert list(directory.glob(".journal-*")) == []


def test_journal_refuses_symlink_without_touching_destination(tmp_path):
    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    external = tmp_path / "external"
    external.write_text("preserve")
    (directory / "journal.json").symlink_to(external)
    with pytest.raises(ValueError):
        save(directory, dict(phase="applied"))
    assert external.read_text() == "preserve"


def test_cli_blocks_experimental_execution_before_any_group_access(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    journal = tmp_path / "must-not-exist.sqlite"
    result = subprocess.run(
        [
            sys.executable,
            str(root / "guardian-blocos.py"),
            "planejar",
            "--bloco",
            "senhas",
            "--grupo",
            str(tmp_path / "absent.json"),
            "--journal",
            str(journal),
            "--output",
            str(tmp_path / "plan.json"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Experimental" in result.stderr
    assert not journal.exists()
