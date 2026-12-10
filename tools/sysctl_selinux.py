"""Accept only policy-default SELinux labels, never arbitrary extended metadata."""

import os
from pathlib import Path
import subprocess

from p2_signed_policy import Denied

ATTRIBUTE = "security.selinux"


def default_context(path):
    try:
        result = subprocess.run(
            ["matchpathcon", "-n", str(path)],
            capture_output=True, text=True, timeout=5, check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise Denied("Cannot verify native SELinux file context") from error
    context = result.stdout.strip().encode("utf-8")
    if not context or b"\x00" in context or any(c in context for c in (b" ", b"\n", b"\t")) or context == b"<<none>>":
        raise Denied("No policy-default SELinux file context")
    return context


def verify_attributes(fd, path):
    attributes = set(os.listxattr(fd))
    if attributes - {ATTRIBUTE}:
        raise Denied("Extended attributes require manual review before file replacement")
    if ATTRIBUTE in attributes:
        if os.getxattr(fd, ATTRIBUTE).rstrip(b"\x00") != default_context(path):
            raise Denied("Non-default SELinux file context requires manual review")


def label_temporary(fd, destination):
    """Label the new inode before atomic rename; failures leave the target intact."""
    attributes = set(os.listxattr(fd))
    if attributes - {ATTRIBUTE}:
        raise Denied("Extended attributes require manual review before file replacement")
    if ATTRIBUTE in attributes or Path("/sys/fs/selinux/enforce").exists():
        expected = default_context(destination)
        actual = os.getxattr(fd, ATTRIBUTE).rstrip(b"\x00") if ATTRIBUTE in attributes else None
        if actual != expected:
            os.setxattr(fd, ATTRIBUTE, expected + b"\x00")
        verify_attributes(fd, destination)
