# SG07-P1 — Semantic inspection v0.3

New files only; no existing module is replaced.

- `semantic_audit.py`: verify SHA-256/JSON/HTML first, then reconcile stored Lynis Hardening Index, version, warnings, suggestions and normalized records with the original `report.dat` bytes.
- `semantic_cli.py`: read-only archive inspection; optionally export a new JSON/HTML audit with local SHA-256 manifest.
- `tests/test_semantic_audit.py`: new integration and adversarial tests.

This is **offline local consistency**, not M00 authenticated collection. It performs no apt, sudo, SSH, or remote operations. The initial production baseline remains blocked by M00's missing authorized operations.

Exit status: 0 when consistent, 2 on error or mismatch.

Usage (Fish, from project root):

```fish
python -m modules.module_07.semantic_cli --archive sg07-results/replay-20261117T095052Z/before
python -m modules.module_07.semantic_cli --archive sg07-results/replay-20261117T095052Z/before --output-root sg07-results --inspection-id inspection-001
python -m pytest modules/module_07/tests -v
```
