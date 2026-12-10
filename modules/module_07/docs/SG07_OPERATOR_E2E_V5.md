# SG07 v0.3 — Operator end-to-end acceptance

This increment adds `modules/module_07/operator.py` and tests. It does not replace or modify existing modules.

## Prerequisites

Install prior SG07 increments in order (baseline, installation, analysis, evidence verification, quality gate); run from project root with Controller virtualenv active.

## Operator modes

- `python -m modules.module_07.operator readiness`: returns JSON with `BLOCKED_M00`, exit code **3** if no M00 port is supplied. No VM access, no installation, no side effects. This reports the status of the provided v0.3 M00 contract, not a dynamic scan of future M00 revisions.
- `python -m modules.module_07.operator replay --server-id <UUID> --output <new-dir>`: runs **synthetic** fixtures through the actual baseline, archive, SHA-256 verification, before/after regression comparator and historical export. Exit code **0** on replay success; status is `REPLAY_PASS_NOT_LIVE` not `SG07_P1=PASS`.
- `python -m modules.module_07.operator verify --archive <existing-baseline-dir>`: validates JSON/HTML and original file hashes without writing; exit code **0** on local-integrity PASS, **2** otherwise. Does not verify M00 receipts.
- `python -m modules.module_07.operator import-offline --report <report.dat> --log <lynis.log> --server-id <UUID> --output <new-dir>`: ingests **already available** originals. Cannot claim original host, M00 authorization or remote integrity; status is `OFFLINE_UNVERIFIED`. It never invokes Lynis.
- `python -m modules.module_07.operator compare --before <baseline.json> --after <baseline.json> --output <new-file>`: descriptive comparison on same UUID; checks chronology/coverage/attestation quality separately. Does not authenticate files. Exit 2 on invalid/cross-server data.

All outputs are created exclusively and are never overwritten. Replays must use fresh paths. Do not point `import-offline` to synthetic fixtures for production proof.

## Acceptance

- 50 tests in current aggregate, including 6 new operator tests (execute locally to verify).
- Replay with synthetic index **62 -> 82** still flags a new critical warning / loss of test coverage (`regression_status=DETECTED`). These numbers are *not* a VM measurement.
- Corrupted archived originals cause local integrity verification to fail.
- Any missing authenticated M00 API leaves real deployment blocked.

## Real baseline blocker

The supplied M00 `security.py` accepts only `AUDIT/general` with empty parameters. To unlock real VM testing, M00 must implement and homologate `audit.lynis.inspect`, `package.install.lynis` and `audit.lynis.run` with signed receipts, server binding, anti-replay and authenticated transfer of original Lynis files. See `M00_INSTALL_LYNIS_CONTRACT.md`. The restricted Agent must never gain generic sudo. M07 installation's `M00LynisPort` awaits an adapter backed by those **supported, verified** operations; fake ports in tests are not proof of real authorization.

`SG07_P1=PASS` may be emitted only after installation/audit on VM Ubuntu and verification of signed evidence through real M00. Do not begin M03 hardening against synthetic metrics.
