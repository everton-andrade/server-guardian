# M00 contract request — restricted Lynis installation and evidence collection

The supplied M00 `sg00/security.py` accepts only `Operation.AUDIT`, `profile=general`, with empty parameters, and its implementation collects inventory. **No M00 installation or Lynis-audit operation exists in the supplied code.** Do not attempt local `sudo`, SSH, `apt`, or an alternate signature scheme in M07.

## Minimum new authorized operations in M00

1. `audit.lynis.inspect`: authenticated OS ID/version from `/etc/os-release`, installed dpkg package identity/version, apt origin verified against distro trusted metadata, Lynis executable version from a successful bounded test run, plus signed receipt and server/request IDs. Do not treat executable presence alone as functional.
2. `package.install.lynis`: restricted broker operation only for package `lynis` from configured **official Ubuntu/Debian distro repositories**, requiring explicit customer-approved request, bound to target server, anti-replay, fixed argv and no shell, no repository changes or package upgrades beyond documented dependencies without explicit policy. Return signed receipt, policy decision, exit code, timeout, timestamp and error state. Installation is idempotent (reinspect before and after).
3. `audit.lynis.run`: allowlisted invocation, bounded time, privilege policy and fixed output locations, read-only hardening policy. Preserve `report.dat` and `lynis.log` from the same run. Return signed receipt plus verified manifests with per-file SHA-256, size, server ID, request ID, Lynis version, times, exit status and completeness.
4. Artifact transport: authenticated, bounded, chunked where necessary (M00 currently limits response size to 65536 bytes). Verify transferred bytes against signed manifest before making paths available to the M07 adapter. Do not follow symlinks; use exclusive file creation.

## Adapter boundary expected by M07

The `M00LynisPort` protocol in `installation.py` requires `inspect_lynis`, `install_lynis`, and `audit_lynis`. These methods MUST be provided by the M00 maintainer (or adapter built solely against its supported API); they MUST verify signatures and bound receipts, server identity, request ID and transferred bytes before returning observations. **Do not construct `Inspection` or `AuditArtifacts(receipt_verified=True)` from untrusted JSON.** These in-memory dataclasses are not evidence of verification by themselves.

`run(None, ...)` returns `installation_authorization_unavailable` without side effects. `run(port, approved_install=False, ...)` never installs; an already installed, verified Lynis may be audited if M00 permits. Failed inspection, rejected installation, incomplete audit or absent verification never returns PASS.

## Remaining acceptance gates

The fake-port tests verify state-machine behavior only, **not** cryptographic verification, privileged broker policy, VM installation, Lynis execution, or signed evidence transport. `SG07_P1=PASS` requires M00 implementation/homologation, live VM end-to-end tests, and verified evidence. Until then the result is `SG07_P1=BLOCKED_M00`.
