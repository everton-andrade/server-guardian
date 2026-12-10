# SG03 -> SG00: request for a bounded privileged read (proposal only)

## Scope

Operation proposal `SG03_SYSCTL_READ_V1`, strictly read-only, with **two** keys:

- `fs.protected_hardlinks`
- `fs.protected_symlinks`

Current VM Ubuntu 22.04 exposes these files as root-readable only. The SG03
unprivileged detector correctly returns `permission_denied`. An ad hoc `sudo cat`
returned `1` for both, but is **not** signed or independently attested evidence.

## Mandatory SG00 requirements (not implemented here)

1. SG00 must approve the operation ID and bind it to server identity, Controller
   identity, request nonce, expiry, inventory context, and an authenticated Agent.
2. Only the broker's explicit allowlist of two exact sysctl paths may be opened;
   do not accept arbitrary paths or command strings from SG03.
3. Read without following symlinks; apply independent path and file-type checks;
   cap bytes, output, execution time, and the number of keys.
4. Do not modify ownership, permissions, values, or persisted configuration.
5. Bind each result to SG00's signed execution receipt or existing evidence chain.
6. Deny unsupported distributions, stale inventory, replayed requests, mismatched
   server identity, missing authorization, and broker/service failures.
7. SG03 consumes only authenticated SG00 output using its parser. A locally
   validated JSON dictionary **does not prove** origin or authorization.
8. The privileged read requires no configuration rollback because it must be
   side-effect-free; any later mutation is a **separate**, separately approved
   transaction with backup, verify and rollback via SG00.

## Sample declaration

`{"schema_version":1,"operation":"SG03_SYSCTL_READ_V1","module_id":"03","keys":["fs.protected_hardlinks","fs.protected_symlinks"],"execution_authorized":false}`

## Policy conflict

KRN-002 expects `kernel.kptr_restrict=1` while SG-03-KPTR desires `2`.
The discrepancy is unresolved and **must not** authorize or trigger a write.

## Homologation and non-goals

Run from the project root (Fish):

`python3 -m unittest modules.module_03.tests.test_privileged_read_contract -v`

Expected: 11 tests pass. Tests use synthetic values, do not contact SG00,
and do not assert signed evidence, permissions, persistence or operational
broker support. Never mark privileged read as deployed until M00 approval,
implementation and separate integration acceptance.

Installation: inspect `unzip -l ~/Downloads/sg03-privileged-read-contract-v0.3.zip`,
then extract with `unzip -n ... -d .` from the project root. No existing files
are overwritten by this increment.

Recovery: remove only the **four** newly installed files listed in this ZIP,
after confirming no other project component depends on them. No VM state
rollback is required because no VM configurations are changed.
