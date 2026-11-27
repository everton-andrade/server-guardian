# SG03 Block 02 / preflight-only increment

This increment **does not apply any kernel setting**. It merely validates a Block 01 diagnostic and constructs a strictly non-executable proposal for `SG-03-KPTR`.

## Installation (Fish, on Debian host)

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
unzip -l ~/Downloads/sg-module03-block02-preflight.zip
unzip -n ~/Downloads/sg-module03-block02-preflight.zip -d .
bash modules/module_03/homologate_block02_preflight.sh
```

## Acceptance

- Existing Block 01 tests still pass, and the additional Block 02 tests pass.
- Invalid system, inventory, sysctl observation or authorization flags fail closed.
- `execution_authorized`, `mutation_performed` and `broker_operation_defined` always remain `false`.
- No privileged operation, service restart, or OS configuration change is performed.

## Recovery

This ZIP adds only five new files under `modules/module_03/` (the proposal module, tests, and homologation script) plus this README. Remove only these files if the increment must be undone. No operating-system rollback is required. Do not remove the pre-existing Block 01 files.

## Critical dependency: approval by Module 00

Module 00's examined `sg00_execution_policy.evaluate()` allows only PRECHECK or PLANNING. The current P2 broker uses a fixture protocol, not a general sysctl write primitive. Do not reuse any fixture action for real host changes.

Request Module 00 ownership to specify and implement a bounded `kernel.kptr_restrict` broker operation with signed authorization, precise VM identity, nonce/replay protection, runtime/persistent backup, transactional rollback, post-change verification and receipts. Until this is approved and tested, no execution integration is permitted.

The proposal is informational, not independently attested or cryptographically bound to the actual remote VM; Module 00 must verify inventory provenance at the trusted boundary.
