"""Contributors can add declarations; conflicts cannot silently replace resources."""
import argparse
import json
from pathlib import Path

import pytest

from contribute_control import create, review, configuration_review
from control_catalog import Catalog


def candidate():
    return Catalog().lookup("SG-03-DMESG").declaration


def test_conflicting_resource_identifies_owner():
    body = dict(candidate(), control_id="SG-03-ALTERNATIVE")
    with pytest.raises(ValueError, match="SG-03-DMESG"):
        review(body, Catalog())


@pytest.mark.parametrize("version", ["0.9.0", "1.0.0"])
def test_changed_definition_requires_new_version(version):
    with pytest.raises(ValueError, match="versão maior"):
        review(dict(candidate(), desired=0, version=version), Catalog())


def test_update_preserves_resource_and_requires_review():
    body = dict(candidate(), version="2.0.0", desired=0)
    assert review(body, Catalog())["state"] == "review_required"
    body.update(parameter="kernel.kptr_restrict", resource="sysctl.kernel.kptr_restrict")
    # Either resource ownership or ID reassignment must deny this proposal.
    with pytest.raises(ValueError):
        review(body, Catalog())


def test_same_id_cannot_change_resource_even_if_unused():
    body = dict(candidate(), version="2.0.0", parameter="kernel.hostname_test",
                resource="sysctl.kernel.hostname_test")
    with pytest.raises(ValueError, match="outro recurso"):
        review(body, Catalog())


def test_create_is_exclusive_and_uses_shared_contract(tmp_path):
    args = argparse.Namespace(id="SG-03-EXAMPLE", parameter="fs.protected_symlinks", desired=1,
        risk="medium", description="Example", rationale="Application review is required",
        catalog=Path(__file__).resolve().parents[1]/"controls", output=tmp_path/"SG-03-EXAMPLE.json")
    result = create(args)
    assert result["state"] == "review_required"
    assert json.loads(args.output.read_text())["requires_backup"] is True
    args.output.write_text("operator edits")
    with pytest.raises(FileExistsError):
        create(args)
    assert args.output.read_text() == "operator edits"


def test_diagnostic_tracks_approved_control_without_protocol_expansion():
    from modules.module_03.policies.catalog import CONTROLS
    from modules.module_03.planners.plan import evaluate
    for control in CONTROLS:
        if control.control_id not in {c.id for c in Catalog().controls}:
            continue
        declaration = Catalog().lookup(control.control_id).declaration
        assert control.desired == str(declaration["desired"])
        assert control.risk == declaration["risk"]
        result = evaluate(control, dict(status="collected", value="0"),
                          dict(distribution="ubuntu", supported_target=True))
        assert result["application"] == "sg-controls plan/execute"
        assert "future block" not in result["rollback"]


def test_configuration_review_reports_potential_conflicts_without_writing(tmp_path):
    directory=tmp_path/"etc/sysctl.d"
    directory.mkdir(parents=True)
    file=directory/"10-kernel.conf"
    original="# operator setting\nkernel.dmesg_restrict = 0 # debug\nkernel/dmesg_restrict=1\n"
    file.write_text(original)
    result=configuration_review(candidate(),tmp_path)
    assert result["potential_persistent_conflicts"] == [dict(file=str(file),line=2,value="0")]
    assert file.read_text()==original
    assert "precedência" in result["interpretation"]


def test_declaration_does_not_remove_legacy_applicability_guard(tmp_path, monkeypatch):
    from modules.module_03.policies import catalog
    from modules.module_03.planners.plan import applicability
    guarded=next(c for c in catalog.CONTROLS if c.control_id=="SG-03-PTRACE")
    directory=tmp_path/"controls"
    directory.mkdir()
    body=dict(candidate(),control_id=guarded.control_id,parameter=guarded.key,
              resource="sysctl."+guarded.key)
    (directory/(guarded.control_id+".json")).write_text(json.dumps(body))
    monkeypatch.setattr(catalog,"__file__",str(tmp_path/"modules/module_03/policies/catalog.py"))
    approved=catalog.approved(guarded)
    assert approved.executable
    assert applicability(approved,dict(distribution="ubuntu",supported_target=True))=="review_required"


def test_configuration_review_does_not_follow_links_outside_requested_root(tmp_path):
    root=tmp_path/"machine"
    directory=root/"etc/sysctl.d"
    directory.mkdir(parents=True)
    outside=tmp_path/"private.conf"
    outside.write_text("kernel.dmesg_restrict=0")
    (directory/"external.conf").symlink_to(outside)
    result=configuration_review(candidate(),root)
    assert not result["potential_persistent_conflicts"]
    assert result["read_issues"]


def test_collector_can_review_one_control_without_rehomologating_the_catalog(tmp_path):
    from collect_homologation import collect
    root=Path(__file__).resolve().parents[1]/"controls"
    published=json.loads((root/"homologation/SG-03-DMESG-1.0.0.json").read_text())
    records=[dict(machine=m["name"],control=m["applied"]["control"],applied=m["applied"],
                  repeated=m["repeated"],recovery=m["local_recovery"]) for m in published["machines"]]
    run=tmp_path/"run.json"
    run.write_text(json.dumps(records))
    output=tmp_path/"reviewed"
    reference=tmp_path/"reference"
    (reference/"homologation").mkdir(parents=True)
    (reference/"SG-03-DMESG.json").write_text(json.dumps(published["machines"][0]["applied"]["control"]))
    (reference/"homologation/trusted-lab.json").write_bytes((root/"homologation/trusted-lab.json").read_bytes())
    collect(run,output,directory=reference,control_ids=["SG-03-DMESG"])
    assert [p.name for p in output.iterdir()]==["SG-03-DMESG-1.0.0.json"]
