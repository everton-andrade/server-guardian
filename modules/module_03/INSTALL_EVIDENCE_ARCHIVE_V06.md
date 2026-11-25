# SG03 — v0.6 evidence archive

Incremental SG03-only installation. No kernel or firewall settings are changed.

## Install (Fish on host)

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
unzip -t ~/Downloads/sg03-authenticated-evidence-v0.6.zip
unzip -n ~/Downloads/sg03-authenticated-evidence-v0.6.zip -d .
.controller-venv/bin/python -m pytest -q modules/module_03/tests
```

## Archive a fresh assessment from original SG00 documents

The SG00 `SG03_SYSCTL_READ_V1=PASS` banner **alone is not evidence**. Supply
original signed requests, original signed Agent responses, and the pinned
Controller/Agent/broker public keys obtained from SG00 trusted configuration.

Create a private, existing directory controlled by the current user (this
**writes to host disk**, not the VM):

```fish
mkdir -m 700 -p ./sg03-evidence-local
```

Execute **only with real input files**:

```fish
env PYTHONPATH=tools:sg-module00-controller-agent-v0.1 \
  .controller-venv/bin/python -m modules.module_03.privileged_read.audit_store_cli \
  --baseline /path/to/baseline.json \
  --exchanges /path/to/exchanges.json \
  --controller-pin /path/to/trusted-controller.json \
  --agent-pin /path/to/trusted-agent.json \
  --broker-pin /path/to/trusted-broker.json \
  --server-id 'TRUSTED_TARGET_UUID' \
  --archive-dir ./sg03-evidence-local
```

The `exchanges.json` must contain `fs.protected_hardlinks` and
`fs.protected_symlinks`, each with `request_b64` and `response_b64` preserving
SG00's original signed bytes. The CLI verifies the two signatures and receipt
through the previously installed SG03/SG00 adapter, then creates an exclusive
`sg03-<uuid>` subdirectory with private `report.json` and `manifest.json`.
Files are never overwritten by the command. The manifest provides SHA-256
**integrity only**: it is not signed by SG03, and its `VERIFIED_AT_CREATION`
label is a local claim, not independently authenticated attestation.

## Acceptance

- Existing SG03 pytest suite passes, plus 10 new archive tests.
- Invalid or missing SG00 proofs prevent archiving.
- Newly archived files have private permissions and SHA-256 consistency.
- No modification to SG00, SG02, broker, sysctl, network or services.
- E2E still requires actual SG00 signed documents and trusted pins.

## Recovery

Archive output: remove only the new archive folder after preserving any
required audit evidence elsewhere. Source changes are additive and can be
reverted by removing exactly the three new Python files and this README.
