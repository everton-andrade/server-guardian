"""An official image must match the exact named entry, format and hash algorithm."""

import pytest

from lab.fresh_install_acceptance import published_digest


@pytest.mark.parametrize("algorithm,size", [("sha256", 64), ("sha512", 128)])
@pytest.mark.parametrize("style", ["gnu", "gnu-binary", "bsd"])
def test_exact_supported_manifest_formats(algorithm, size, style):
    digest = "a" * size
    lines = {"gnu": digest + "  image.qcow2", "gnu-binary": digest + " *./image.qcow2",
             "bsd": algorithm.upper() + " (image.qcow2) = " + digest}
    assert published_digest(lines[style], "image.qcow2", algorithm) == digest


@pytest.mark.parametrize("text", [
    "a" * 64 + "  other.qcow2", "SHA256 (other.qcow2) = " + "a" * 64,
    "SHA512 (image.qcow2) = " + "a" * 128, "g" * 64 + "  image.qcow2",
    "a" * 63 + "  image.qcow2", "", "SHA256 (image.qcow2.extra) = " + "a" * 64,
])
def test_missing_ambiguous_or_malformed_entries_do_not_select_another_image(text):
    with pytest.raises(RuntimeError):
        published_digest(text, "image.qcow2", "sha256")


@pytest.mark.parametrize("other", ["a", "b"])
def test_duplicate_names_are_refused_even_if_digests_agree(other):
    text = "a" * 64 + "  image.qcow2\nSHA256 (image.qcow2) = " + other * 64
    with pytest.raises(RuntimeError):
        published_digest(text, "image.qcow2", "sha256")


def test_unsupported_digest_is_not_silently_downgraded():
    with pytest.raises(ValueError):
        published_digest("a" * 32 + "  image.qcow2", "image.qcow2", "md5")
