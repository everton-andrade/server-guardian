# SG07-P1 — Local evidence-verification increment v0.3

## Scope

Adds an independent, read-only `verify_baseline_archive(root)` operation.
Checks that a baseline directory holds:

- `baseline.json`: strict `sg07-baseline-1` format, unique JSON keys and canonical server UUID.
- `baseline.html`: exact deterministic rendering of the JSON document.
- `report_dat.original`: SHA-256 and byte length matching its individual metadata.
- `lynis_log.original`: SHA-256 and byte length matching its individual metadata.

Reading is bounded, regular-file-only, and refuses final symlinks. Files that
change during reading are rejected when detectable via filesystem metadata.
No file is rewritten or created during verification.

## Trust boundary

The result field `authenticity=NOT_VERIFIED_BY_M00` is intentional.
A malicious writer with access to the entire archive could replace the
originals and metadata together. Therefore local checks establish **internal
consistency only**. The M00 signature/receipt and trusted external digest are
necessary for remote authenticity; no parallel signing mechanism is provided.

The operation does not start Lynis, install packages or run privileged commands.
The live `SG07_P1=PASS` gate remains blocked until M00 supports and homologates
its restricted inspect/install/audit operations.

## Integration API

```python
from pathlib import Path
from modules.module_07.evidence_verifier import verify_baseline_archive

result = verify_baseline_archive(Path("/path/to/baseline_001"))
assert result.valid, result.issues
```

## Test command

`python -m pytest modules/module_07/tests -v`

The ZIP contains only **new files** in `modules/module_07/` and can be
applied using `unzip -n` without replacing earlier modules.
