# SG07-P1 offline-analysis increment (v0.3)

This ZIP adds **new** files, so `unzip -n` is safe with previously delivered increments.
No M00/M02/main.py changes; no subprocess, SSH, sudo or apt operations.

- `lynis_parser.py`: parse preserved Lynis `.dat` bytes; retain repeated records;
  never infer PASS from a test's execution; invalid/missing indices become inconclusive.
- `benchmark.py`: compare reports for the **same server UUID**; report index
  delta, new/resolved warnings, new/resolved suggestions, and lost test coverage.
  Even a higher index can coexist with a regression. Cross-version comparisons
  require review: tests and applicability can change.
- `history.py`: export immutable-by-creation local JSON/HTML reports and
  per-file SHA-256 manifest. The local unsigned manifest can detect accidental
  or subsequent alterations against a trusted stored digest; it is NOT an M00
  signature or tamper-proof against an attacker who can rewrite every file.
- `tests/test_analysis_v2.py`: synthetic fixtures; regression, failure, and
  tampering tests.

## Original evidence

Original Lynis log and report archiving and their individual SHA-256 digests
remain handled by the previously delivered `baseline.py`. This increment
adds a separate local SHA-256 index for exported JSON/HTML documents. Real
signed receipts and verified remote collection still depend on the restricted
M00 operations in `M00_INSTALL_LYNIS_CONTRACT.md`.

## Status

Offline tests do not establish a real initial Hardening Index. Until the
M00 contract is delivered and executed, `SG07_P1=BLOCKED_M00`.
