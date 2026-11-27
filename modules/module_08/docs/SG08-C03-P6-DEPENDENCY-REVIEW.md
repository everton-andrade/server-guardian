# SG08-C03-P6 — Dependency inventory and license review

The tool inspects **only direct SG08 Python runtime dependencies** (`cryptography`, `pydantic`) using installed package metadata. It does **not** enumerate transitive dependencies, Linux packages, or runtime tools (such as Lynis). The SHA-256 represents the canonical inventory entries; it is **not** an authenticity signature.

Run (Fish, at project root):

```fish
.controller-venv/bin/python -m modules.module_08.distribution.dependency_inventory
```

`complete=true` means metadata is present; it **does not** mean commercial distribution is legally approved. Before any release, manually review license terms and notices for:

- every Python direct and transitive dependency in the shipped environment;
- every bundled system component, including Lynis and any utilities;
- the distribution model (bundled, dynamically invoked, or fetched separately);
- applicable source-code, notice, license-text and attribution obligations.

Record the reviewed versions, hashes, licenses, conclusions and reviewer in a separate release dossier. Do not publish secrets or customer data in this dossier. Unknowns block commercial sign-off.

This increment does not edit or execute any other module, operate on customer hosts, or claim SG08_RELEASE=PASS.
