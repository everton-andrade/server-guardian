"""Backward-compatible SG01 CLI public entry points."""
from __future__ import annotations

from .application import run
from .arguments import (
    DEFAULT_AFTER,
    DEFAULT_BEFORE,
    DEFAULT_FIXTURE,
    DEFAULT_HISTORY,
    DEFAULT_INVENTORY,
    DEFAULT_LICENSE,
    DEFAULT_LYNIS,
    DEFAULT_SECURITY,
    build_parser,
)


def main() -> None:
    """Launch the command-line application."""
    raise SystemExit(run())
