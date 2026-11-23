"""Run SG08 tests with socket construction blocked inside this Python process."""

from __future__ import annotations

import socket
import sys
from typing import NoReturn


class _BlockedSocket(socket.socket):
    """Preserve socket class attributes for tests that patch ``connect``."""

    def __new__(cls, *args: object, **kwargs: object) -> NoReturn:
        """Fail before creating an underlying operating-system socket."""
        raise RuntimeError("SG08_OFFLINE_NETWORK_ATTEMPT")


def main() -> int:
    """Run pytest while denying direct Python socket construction."""
    try:
        import pytest
    except ImportError:
        print("SG08_OFFLINE=BLOCKED reason=pytest_missing", file=sys.stderr)
        return 2

    original_socket = socket.socket
    try:
        socket.socket = _BlockedSocket
        result = pytest.main(["-q", "modules/module_08/tests"])
    finally:
        socket.socket = original_socket

    status = "PASS" if result == 0 else "FAIL"
    print(f"SG08_PYTHON_SOCKET_FREE_TESTS={status}")
    return int(result)


if __name__ == "__main__":
    raise SystemExit(main())
