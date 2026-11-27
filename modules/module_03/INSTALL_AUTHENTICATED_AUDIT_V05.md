# SG03 — Authenticated audit merge v0.5

Scope: new SG03 files only. No privileged execution, no sysctl writes, no changes to SG00/SG02. Requires existing SG03 v0.4 `privileged_read/verified.py` and its SG00 dependencies for **real** verification.

## Purpose

The SG00 v1 protocol authenticates two protected sysctls separately. This increment consumes the original signed request and signed Agent response for **each** parameter, checks both Agent and root-broker signatures with SG00's own verifiers, binds them to an explicitly specified server ID, and merges only verified values into the six-control KRN baseline.

The returned JSON preserves original signed documents as base64, their SHA-256 digests, verification decisions and per-control provenance. Evidence reports are printed to stdout, **not signed by SG03**. Do not present output from a locally supplied pin file as independently trusted unless those pins were obtained via the SG00 trust process. No remote network calls occur in this module.

The four other KRN observations remain `local_procfs_read_unattested` and cannot be called SG00-verified. Persistent configuration remains `NOT_VERIFIED`; KPTR=1 vs 2 policy conflict remains unresolved. A missing proof, signature failure or wrong server is `INCONCLUSIVE`, never PASS.

## Install (Fish, controller host)

```fish
cd /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
unzip -t ~/Downloads/sg03-authenticated-audit-v0.5.zip
unzip -n ~/Downloads/sg03-authenticated-audit-v0.5.zip -d .
.controller-venv/bin/python -m pytest -q modules/module_03/tests
```

The ZIP is additive. It does not overwrite previous module files. To sync the new code to the VM, `vagrant rsync` **writes files in `/vagrant`**; execute only when you intend to update that directory. The SG03 merge itself should run on the controller with original authenticated SG00 documents.

## Offline verification (once SG00 exports request/response artifacts)

Prepare a JSON `exchanges.json` from the actual SG00 signed bytes (base64; two entries), without reconstructing or re-signing them:

```json
{
  "fs.protected_hardlinks": {"request_b64": "...", "response_b64": "..."},
  "fs.protected_symlinks": {"request_b64": "...", "response_b64": "..."}
}
```

Also supply the six-control runtime baseline JSON and existing **trusted** SG00 public identity documents for Controller, Agent and broker. `--server-id` must be the intended SG00 target UUID. This command has no network or privileged access:

```fish
env PYTHONPATH=tools:sg-module00-controller-agent-v0.1 \
 .controller-venv/bin/python -m modules.module_03.privileged_read.audit_cli \
 --baseline /path/to/kernel-baseline.json \
 --exchanges /path/to/exchanges.json \
 --controller-pin /path/to/trusted-controller.json \
 --agent-pin /path/to/trusted-agent.json \
 --broker-pin /path/to/trusted-broker.json \
 --server-id 'TRUSTED_TARGET_UUID' > /path/to/new-sg03-audit.json
```

Exit codes: 0 = both authenticated; 3 = incomplete/unverified; 2 = invalid input. Each signed exchange must be a distinct authorized read by SG00. SG00 remains responsible for replay rejection, authorization and producing the original signed artifacts. This package cannot manufacture them from the SG00 acceptance PASS banner.

## E2E acceptance remaining

1. Receive exact serialized signed requests and signed Agent responses for the two reads from SG00, plus verified SG00-pinned public identities.
2. Execute offline merge and confirm `authenticated_count=2`, `e2e_status=VERIFIED`, `summary` and evidence hashes; compare values against the independently observed VM state.
3. Test altered signature, wrong pinned broker key, wrong target, missing receipt and duplicates against the actual SG00 verifier.
4. Persist and externally verify evidence using the existing SG00/SG02 workflow. A printed local JSON is not a cryptographically signed report by itself.

No `apply` operation is implemented or authorized. For recovery, delete only files introduced by this increment; there are no system settings to revert.
