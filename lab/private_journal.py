"""Atomic private JSON persistence shared by experimental lab transactions."""

import json
import os
from pathlib import Path
import tempfile


def save(directory, document):
    directory = Path(directory)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Unsafe journal directory")
    info = directory.stat()
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("Private journal directory required")
    target = directory / "journal.json"
    if target.is_symlink():
        raise ValueError("Unsafe journal target")
    fd, name = tempfile.mkstemp(prefix=".journal-", dir=directory)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        parent = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    finally:
        temporary.unlink(missing_ok=True)
