# SG08-C03-P3 — Offline release signing

The SG08 client component ZIP (`SG08-MANIFEST.json`) supports SHA-256 integrity checks. This increment adds **detached Ed25519 authenticity** (`release.json`). Both checks must pass; signatures do not provide operational authorization.

## Trust boundary

- The client uses `verify_signed_release(bundle_path, attestation_path, trusted_release_keys)`.
- The administrative issuer, never shipped to customers, uses `issuer.release_signing.sign_release(bundle, destination, key_id, private_key)`.
- Generate and store an **independent release-signing private key** outside Git. Do not reuse license or Module 00 keys.
- Install trusted release public keys by an independently authenticated channel. Do not fetch the public key and its alleged fingerprint from the same untrusted download and call that trust.
- The caller must verify before extraction/installation. This increment does **not** automatically install packages or alter Module 00.
- Inputs must reside in a directory inaccessible to untrusted local writers during verification; file replacement between checking and extraction is outside the trust guarantees of this API.

## Signed bytes

`b"SERVER-GUARDIAN-RELEASE-V1\\x00"` followed by ASCII JSON with sorted keys and no whitespace of exactly `schema_version`, `kind`, `key_id`, `release_sha256`. The hash is of the complete ZIP bytes; the signature is unpadded canonical Base64url.

## Outstanding release conditions

- No SG08 production execution enforcement is implemented in Module 00. The preflight adapter remains advisory.
- Full Ubuntu/Debian matrix, authenticated installation, code-signing key operations, package third-party licensing audit, and commercial legal/fiscal launch remain pending.
