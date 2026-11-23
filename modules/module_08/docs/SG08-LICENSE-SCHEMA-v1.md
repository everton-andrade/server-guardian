# SG08-LICENSE-SCHEMA-v1

Status: implemented cryptographic verifier; NOT an activation or authorization system.

## Contract

The root JSON object contains exactly `schema_version`, `payload`, and `signature`.
`schema_version` is integer `1` (not boolean). `payload` contains exactly:

- `license_id`: ASCII `[A-Za-z0-9][A-Za-z0-9_-]{7,127}`.
- `product`: exactly `server-guardian`.
- `edition`: exactly `professional` (Community has no license file).
- `issued_at`, `not_before`, `expires_at`: UTC seconds `YYYY-MM-DDTHH:MM:SSZ`.
- `max_servers`: integer 1–100000, not boolean.
- `features`: 1–32 sorted, unique ASCII tokens matching `[a-z][a-z0-9_-]{0,63}`.
- `issuer_key_id`: one ASCII token using the same token pattern.

Date relation: `issued_at <= not_before < expires_at`. Actual expiration is not
checked in Block 01; it belongs to Block 02. Unknown fields, JSON duplicate
keys at any depth, floats, NaN/Infinity, invalid UTF-8, invalid or oversized
files (>65536 bytes), invalid types, and malformed timestamps are rejected.

## Signature

Ed25519 signs the ASCII bytes:

`b"SERVER-GUARDIAN-LICENSE-V1\x00" + canonical_json({"schema_version": 1, "payload": payload})`

Canonical JSON uses `json.dumps(sort_keys=True, separators=(",", ":"),
ensure_ascii=True, allow_nan=False)` and UTF-8/ASCII encoding. Because every
signed field is ASCII, no Unicode normalization is needed. No transport-level
whitespace is signed. `signature` is the 64-byte Ed25519 signature encoded as
unpadded base64url (exactly 86 characters). The version, product, license
rights, and issuer-key ID are signed. Envelope contains no other properties.

A caller passes `Mapping[str, bytes]` of trusted issuer IDs to raw 32-byte
Ed25519 public keys. Unknown issuers fail closed. The public verifier contains
no key generation or issuance interface; tests create ephemeral fixture keys.

## API

`from modules.module_08 import verify_license, LicenseStatus`

`verify_license(document: bytes, trusted_keys: Mapping[str, bytes])` returns
`VerificationResult(status, license)` where `license` is populated only for
`valid_signature`. Other statuses: `invalid_format`, `unsupported_version`,
`unknown_issuer`, `invalid_signature`.

**WARNING:** `valid_signature` only authenticates the document. It does NOT
check expiration, activation, revocation, features, server entitlement, or
operational authorization. Never use it alone to authorize hardening.

## Distribution boundaries

- Issuer and production private keys must live in separate private tooling.
- No issuer or private key is included in this increment.
- Real, trusted issuer public keys must come from an authenticated distribution
  mechanism; do not accept them from a license file or arbitrary configuration.
- No changes to modules 00–07, service state, broker, or operating system.
- The verifier does not read files, spawn subprocesses, or make network calls.
- Python >=3.10, cryptography >=38,<47, pydantic >=2.8,<3.

## Next gates

Block 02: commercial policy and time handling. Block 03: offline installation
activation. Block 05: signed revocation lists and key lifecycle. Block 06:
Controller adapter after independent approval. Do not ship Professional as
commercially enforced until these gates are completed and homologated.
