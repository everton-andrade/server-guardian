"""Publication must reject private files and paths escaping the report tree."""

import pytest

from lab.export_platform_homologation import check_boots, copy_reports


def test_symlink_cannot_export_private_state(tmp_path):
    source = tmp_path / "reports"
    source.mkdir()
    outside = tmp_path / "private.json"
    outside.write_text('{"test_secret":"not-for-publication"}')
    (source / "audit.json").symlink_to(outside)
    with pytest.raises(ValueError, match="Unsafe public evidence path"):
        copy_reports(source, tmp_path / "public")
    assert not (tmp_path / "public/audit.json").exists()


def test_output_cannot_recurse_into_the_source_tree(tmp_path):
    source = tmp_path / "reports"
    source.mkdir()
    (source / "audit.json").write_text('{"status":"passed"}')
    with pytest.raises(ValueError, match="separate"):
        copy_reports(source, source / "public")
    assert not (source / "public").exists()


@pytest.mark.parametrize("name", ["credentials.json", "lab.json", "private.key", ".env"])
def test_private_state_is_not_published_even_when_under_reports(tmp_path, name):
    source = tmp_path / "reports"
    source.mkdir()
    (source / name).write_text("synthetic-private-fixture")
    with pytest.raises(ValueError, match="Private material"):
        copy_reports(source, tmp_path / "public")


def test_private_key_header_in_ordinary_report_is_refused(tmp_path):
    source = tmp_path / "reports"
    source.mkdir()
    (source / "audit.txt").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nsynthetic-fixture")
    with pytest.raises(ValueError, match="Private key"):
        copy_reports(source, tmp_path / "public")


def test_plain_public_evidence_is_preserved_without_vm_payload(tmp_path):
    source = tmp_path / "reports"
    source.mkdir()
    (source / "audit.json").write_text('{"status":"passed"}')
    (source / "disk.qcow2").write_bytes(b"synthetic-disk-fixture")
    output = tmp_path / "public"
    copy_reports(source, output)
    assert (output / "audit.json").read_bytes() == (source / "audit.json").read_bytes()
    assert not (output / "disk.qcow2").exists()


def test_reboot_label_does_not_replace_distinct_boot_ids():
    with pytest.raises(ValueError, match="distinct reboots"):
        check_boots([], {phase: "same-boot" for phase in ["applied_and_repeated", "after_apply_reboot",
                    "after_rollback_reboot", "native_after_fixture_removal"]})


def test_application_and_signed_receipt_must_describe_the_same_boot():
    api = dict(applied_and_repeated="boot-a", after_apply_reboot="boot-b",
               after_rollback_reboot="boot-c", native_after_fixture_removal="boot-d")
    record = dict(applied=dict(boot_id="different-guest", result={}))
    with pytest.raises(ValueError, match="boot mismatch"):
        check_boots([record], api)
