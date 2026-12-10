# SG07-P1 incremental package v0.3 — authorized Lynis lifecycle

This increment adds **only new files** under `modules/module_07/` and does not overwrite the earlier `baseline.py` implementation. Current M00 remains unchanged and cannot yet install or run Lynis.

## Verify after extract (Fish)

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
python3 -m pytest modules/module_07/tests/test_installation.py -v
python3 -m pytest modules/module_07/tests -v
```

Missing M00 adapter returns `installation_authorization_unavailable`. The `FakePort` tests simulate M00 behavior, not a real authorized install. Do **not** treat the tests as a live baseline. Contract: `docs/M00_INSTALL_LYNIS_CONTRACT.md`.
