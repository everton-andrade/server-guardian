"""Process-kill tests using a temporary unprivileged fixture."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
# Existing stage 11/12 transaction engine is in tools/ of the v0.3 project.
from transaction_lab import LabTransactions  # noqa: E402
from p2_crash_worker import crash_worker  # noqa: E402


def test_crash_recovery(tmp_path: Path) -> None:
    for point in ('before_replace', 'after_replace'):
        root = tmp_path / point
        engine = LabTransactions(root)
        engine.initialize_fixture()
        before = engine.target.read_bytes()
        txid = engine.prepare(b'broker=alpha\n')
        code = (
            'import sys; '
            f'sys.path.insert(0, {str(ROOT / "tools")!r}); '
            'from p2_crash_worker import crash_worker; '
            f'from pathlib import Path; crash_worker(Path({str(root)!r}), {txid!r}, {point!r})'
        )
        worker = subprocess.run([sys.executable, '-c', code], check=False,
                                capture_output=True, timeout=10)
        assert worker.returncode == 91
        assert engine.status(txid) == 'applying'
        assert {'id': txid, 'status': 'rolled_back'} in engine.recover()
        assert engine.target.read_bytes() == before
        assert engine.unresolved() == []
