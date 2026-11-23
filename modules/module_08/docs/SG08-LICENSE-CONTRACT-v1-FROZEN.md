# SG08 commercial wire contract v1 — FROZEN

**Scope:** byte-level interoperability of the M08 client verifier and the private
issuer. **Not a claim of full commercial release readiness.**

## Frozen message families

1. **License**: JSON envelope with exactly `schema_version`, `payload`,
   `signature`. `schema_version=1`; Ed25519; signing prefix
   `SERVER-GUARDIAN-LICENSE-V1\x00` and the canonical JSON of the envelope
   without the signature. Commercial payload is defined by
   `modules/module_08/contracts/license_models.py`.
2. **Activation request**: JSON with `schema_version`, `license_id`,
   `installation_id`. Installation ID is random, persistent and independent of
   the M00 operational identity. No private key is transferred.
3. **Activation certificate**: JSON envelope with `schema_version`, `payload`,
   `signature`; Ed25519 signing prefix `SERVER-GUARDIAN-ACTIVATION-V1\x00`.
   The certificate cryptographically binds license ID and installation ID.
4. **Commercial trusted key registry**: JSON `schema_version=1`, `keys` mapping
   key IDs to unpadded base64url raw 32-byte Ed25519 public keys. Registry is
   accepted only when its SHA-256 pin originates from an independent trusted
   channel, **not** the same untrusted download.
5. **Client distribution**: SG08-only ZIP with `SG08-MANIFEST.json` and member
   SHA-256 digests. Detached Ed25519 attestation uses domain prefix
   `SERVER-GUARDIAN-RELEASE-V1\x00`; release trust is **separate** from
   commercial license-issuer trust.

Canonicalization: ASCII UTF-8 JSON, lexicographic field order, `,`/`:`
separators, no extra whitespace. Reject duplicate properties, floating point,
non-finite values, unknown fields, booleans where integers are required, and
noncanonical base64url signature data. UTC dates have second precision and
terminal `Z`. Files are size-bounded.

## Compatibility and change governance

- Existing v1 validators **must not reinterpret a previously signed v1 byte
  sequence** after a library or application update.
- Changes to field meaning, signing prefixes, canonicalization, required
  fields, or algorithms require **schema v2**, parallel verification, explicit
  migration, and negative backward-compatibility tests.
- `valid_signature` is **not** an operational authorization. Expiration,
  activation, revocation, and entitlements remain separate checks.
- The Community edition is locally limited and uses no commercial license.
- Do not distribute private key material, private issuer modules, operational
  M00 secrets, or test fixtures with customer identity.

## Scope of this freeze

The freeze applies to the **license and activation wire contract and SG08
component release attestation format**, not to commercial pricing, new CLI
features, authorized hardening operations, or the whole Server Guardian
product. This document is a version-control baseline. Release readiness still
requires the M00 operational gate, VM acceptance, and legal review.
