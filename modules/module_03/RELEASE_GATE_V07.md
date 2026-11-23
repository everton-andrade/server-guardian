# SG03 Release gate v0.7

This increment adds no broker or sysctl operations. It never changes kernel
configuration. A PASS requires pytest, Flake8 for syntax and correctness
(`--select=E9,F63,F7,F82`), and two independently SG00-verified signed
exchanges archived by the existing v0.6 CLI. Missing evidence or absent
tooling blocks release. Type checking and complexity reports can be run
separately during development.

Run from project root on Fish:

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
.controller-venv/bin/python -m modules.module_03.release_gate
```

With signed E2E evidence, pins, and existing owned evidence directory:

```fish
.controller-venv/bin/python -m modules.module_03.release_gate \
  --baseline /path/to/baseline.json \
  --exchanges /path/to/signed-exchanges.json \
  --agent-pin /path/to/agent-public.json \
  --broker-pin /path/to/broker-public.json \
  --controller-pin /path/to/controller-public.json \
  --server-id SERVER_UUID \
  --archive-dir /path/to/existing/private/evidence-directory
```

The `signed-exchanges.json` input must map each of
`fs.protected_hardlinks` and `fs.protected_symlinks` to an object containing
`request_b64` and `response_b64` with original SG00-signed bytes. Use trusted,
pinned public identities only. Never fabricate or regenerate responses.

Exit codes: 0 PASS; 1 BLOCKED. In a BLOCKED run, the JSON identifies each
failure, missing tool, or missing real evidence. The existing v0.6 archive
uses an exclusive new directory and does not overwrite prior reports.

**Limit:** a passing offline check proves the supplied evidence validates; it
is not proof of persistence after reboot or of a write authorization. Check
SG00's source-side signed acquisition and identity separately.
