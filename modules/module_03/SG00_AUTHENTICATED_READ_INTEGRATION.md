# SG03 authenticated read adapter — v0.4

This increment only adds `privileged_read/verified.py` and its tests.
It never issues an SSH command, opens `/proc/sys`, calls `sudo`, or changes a system setting.

## Exact SG00 dependencies

At runtime, with the existing `tools` and `sg-module00-controller-agent-v0.1`
on `PYTHONPATH`, the adapter uses **existing** SG00 verification functions:

- `sg00.identity.verify(canonical_bytes, signature, pinned_identity)`
- `sg00_lynis_broker_receipts.verify(receipt, signed_request, value, pinned_broker_key)`

The broker receipt's historic `sg00.lynis-broker-receipt.v1` schema is retained.
No new cryptographic key, executor, privilege, receipt format, or approval mechanism.

`verify_response()` accepts the **original controller-signed request bytes**,
the **original Agent-signed response bytes**, and separately pinned Controller,
Agent, and broker identities. Only after cryptographic verification, exact
schema matching, and binding checks does it return `VerifiedReading`.
`observation()` maps it to an existing SG03 collected observation.

The `agent_verify` and `broker_verify` injection points are strictly for
isolated unit tests: production callers must omit these arguments.
On failure, the adapter raises `VerificationError`; consumers must report
`unverified`/`unavailable`, NEVER PASS and NEVER a default kernel value.

## Test on host (Fish)

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
.controller-venv/bin/python -m unittest modules.module_03.tests.test_sysctl_authenticated -v
```

## Pending E2E acceptance

1. SG00 must first pass its own VM read-only acceptance procedure.
2. Feed the **actual** signed SG00 request and response to the adapter,
   with the trusted pins already maintained by SG00. Do not read the broker
   public key from an unverified endpoint and silently consider it trusted.
3. Verify both supported parameters agree with independently collected values.
4. Verify negative cases: invalid Agent signature, wrong broker pin, wrong
   machine, replay at SG00, missing/malformed receipt.
5. Record request, response, hashes, verification verdict, and OS/kernel
   inventory through the existing evidence workflow before claiming E2E PASS.

**No kernel changes are permitted by this increment.**
The `kernel.kptr_restrict` value 1 vs 2 policy conflict remains unresolved.
