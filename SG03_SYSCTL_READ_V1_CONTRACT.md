# SG03_SYSCTL_READ_V1 — M00 authenticated read-only contract

## Scope

Only `fs.protected_hardlinks` and `fs.protected_symlinks`. Broker reads
`/proc/sys/fs/protected_hardlinks` or `/proc/sys/fs/protected_symlinks`
using constant names and `O_NOFOLLOW`, without shell, subprocess, or writes.
The Agent remains non-root (`sgagent`). This protocol does not authorize
sysctl changes, arbitrary path reads, or new execution services.

## Request

Canonical JSON (UTF-8, sorted keys, no whitespace, no NaN), maximum 4096
bytes, newline framed on the existing transport. Exact fields:

```json
{
  "schema": 1,
  "purpose": "sg00.sysctl-read-authorization.v1",
  "operation": "SG03_SYSCTL_READ_V1",
  "parameter": "fs.protected_hardlinks",
  "request_id": "<canonical UUID>",
  "execution_id": "<canonical UUID>",
  "controller_id": "<registered canonical UUID>",
  "server_id": "<registered canonical UUID>",
  "issued_at": "<UTC ISO-8601 timestamp ending in Z>",
  "expires_at": "<UTC ISO-8601 timestamp ending in Z>",
  "nonce": "<48 lowercase hex characters>",
  "signature": "<base64 Ed25519 signature>"
}
```

Controller signs `b'server-guardian/sg03/sysctl-read/authorization/v1\0' +
canonical(request_without_signature)` using the **existing Controller key**.
Broker resolves trust from existing root-protected P2 policy and consumes the
nonce and `request_id` in **the same P2 replay database** before reading.
Clock skew tolerance: 30 seconds; expiry at most 120 seconds after issuance.

## Authenticated response

Existing Agent signs canonical JSON of the complete unsigned outer document,
using its existing identity (no new signing key):

```json
{
  "schema": "sg00.sysctl-agent-result.v1",
  "request_id": "<same request_id>",
  "execution_id": "<same execution_id>",
  "server_id": "<Agent identity UUID>",
  "broker_server_id": "<request server_id>",
  "operation": "SG03_SYSCTL_READ_V1",
  "parameter": "fs.protected_hardlinks",
  "broker_result": {
    "schema": "sg00.sysctl-broker-result.v1",
    "request_id": "<same request_id>",
    "execution_id": "<same execution_id>",
    "controller_id": "<same controller_id>",
    "server_id": "<same server_id>",
    "operation": "SG03_SYSCTL_READ_V1",
    "parameter": "fs.protected_hardlinks",
    "completed_at": "<UTC timestamp>",
    "result": {
      "schema": "sg00.sysctl-read-value.v1",
      "parameter": "fs.protected_hardlinks",
      "value": 1,
      "changed": false,
      "source": "procfs"
    },
    "broker_receipt": {
      "schema": "sg00.lynis-broker-receipt.v1",
      "request_id": "<same request_id>",
      "execution_id": "<same execution_id>",
      "controller_id": "<same controller_id>",
      "server_id": "<same server_id>",
      "operation": "SG03_SYSCTL_READ_V1",
      "result_sha256": "<sha256 of canonical result>",
      "signature": "<base64 broker Ed25519 signature>"
    }
  },
  "signature": "<base64 existing Agent signature>"
}
```

**Compatibility note:** broker receipts intentionally retain the existing
`sg00.lynis-broker-receipt.v1` schema and existing Lynis receipt verification
function because no parallel signing infrastructure is permitted. This schema
name is historical and **does not** imply a Lynis operation. Its `operation`
and `result_sha256` fields bind the actual SG03 result. The SG03 adapter MUST
verify the receipt with `sg00_lynis_broker_receipts.verify(...)` and a trusted,
pinned **broker public key**. The Agent and broker keys are distinct.

## SG03 adapter verification (mandatory)

1. Validate outer exact schema, IDs, `operation`, `parameter` and execution ID
   against the original signed request. Reject missing or extra fields.
2. Verify Agent Ed25519 signature over canonical outer JSON without signature
   against pinned Agent identity; check Agent server ID separately.
3. Validate nested broker schema, request/controller/server/execution IDs,
   operation and parameter and the value schema: integer `0` or `1`, `changed`
   **false**, `source=procfs`.
4. Verify broker receipt against pinned broker key, exact request and nested
   `result`. Check `result_sha256=SHA256(canonical(result))`. Do not trust a
   naked boolean such as `signature_verified`.
5. Reject mismatched targets or absent signatures. Store original request,
   signed response and independent verification verdict as SG03 evidence.
6. On missing broker, socket error, timeout, corrupted response or any check
   failure return `unverified/unavailable` (never pretend kernel value is `0`).

Broker response maximum 8192 bytes. Procfs read maximum 17 bytes and 2-second
elapsed-time check (no arbitrary process is spawned). SSH Agent response
maximum 65536 bytes. A read can fail safely without changing kernel state.

## Homologation

```fish
.controller-venv/bin/python tools/sg00_sysctl_validate.py
env PYTHONPATH=tools:sg-module00-controller-agent-v0.1 .controller-venv/bin/python tools/sg00_sysctl_acceptance.py
./lab.sh p1-verify
./lab.sh audit
```

Production use requires a separate acceptance on each supported OS release.
The laboratory acceptance tests Ubuntu 22.04; Debian remains pending.
