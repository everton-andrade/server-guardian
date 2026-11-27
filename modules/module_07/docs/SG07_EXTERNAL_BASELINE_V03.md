# SG07 — External baseline ingestion (v0.3)

Only archives original Lynis evidence provided by the operator. No Lynis execution,
SSH, broker call, network connection, privilege escalation or signature creation.

## Source separation

The **sg07-lab** independent VM produced a hardening index **56** according to
operator output. A distinct M00 audit reported **58** for a different execution.
These results must not be conflated. Importing SG07 lab artifacts with
`--expected-index 58` must fail.

M00 execution ID `550cd61e-0e3d-4117-8a5e-ca5569239419` is not associated
with the independent VM evidence and should not be supplied for that import.

## Expected inputs

- `lynis.log` copied from sg07-lab
- `lynis-report.dat` copied from sg07-lab
- `SHA256SUMS` produced on sg07-lab from those exact two copied files
- stable server UUID (reused for the same VM in later comparisons)

## Import

```
python -m modules.module_07.external_baseline \
  --report sg07-results/external-input-001/lynis-report.dat \
  --log sg07-results/external-input-001/lynis.log \
  --sha256sums sg07-results/external-input-001/SHA256SUMS \
  --output sg07-results/BASELINE_001 \
  --server-id "$SERVER_ID" \
  --expected-index 56
```

Nonzero exit means FAIL, not completed baseline. Keep failure artifacts for
investigation; never re-run imports into existing output directory.

## Verification

```
python -m modules.module_07.operator verify --archive sg07-results/BASELINE_001
python -m modules.module_07.semantic_cli --archive sg07-results/BASELINE_001
```

Expected results: locally consistent archived originals, no cryptographic
source attestation. SHA-256 only confirms equality to the checksum manifest,
not that the external VM was the true origin. `SG07_BASELINE=PASS` applies only
to the external technical baseline, **not** to M00-authorized E2E homologation.
