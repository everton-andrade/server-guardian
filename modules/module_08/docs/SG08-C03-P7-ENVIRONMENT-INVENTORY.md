# SG08-C03-P7 — Installed Python environment inventory

This inventory complements C03-P6, which only covered **direct** SG08 dependencies.

- Enumerates installed Python distributions in the current interpreter.
- Reports normalized package name, version, and declared license metadata.
- Omits installation paths, email addresses, credentials, and runtime host IDs.
- Sorts deterministically and emits SHA-256 of the package list.
- Flags missing license metadata and duplicate or malformed entries.

**Not a dependency closure, not a vulnerability scanner, not a product SBOM, and not legal approval.** The venv may include unrelated development packages and may omit system binaries (including Lynis), OS packages and the private issuer. The report is informational and must not be treated as an entitlement or release permit.

Use the Controller's venv on **each** target distribution. Document its OS release separately. Do not upload host/private keys or local activation state. Review obligations of each redistributed package and tool with counsel.
