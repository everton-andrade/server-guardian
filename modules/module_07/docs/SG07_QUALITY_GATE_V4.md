# SG07-P1: Quality Gate v4

`audit_quality.assess_comparison(before, after)` is a pure offline comparison
adapter for normalized Lynis audit documents (same server UUID).

- Reads timestamps with timezone; flags missing/reversed chronology.
- Warns when Lynis versions differ, invalidating a straightforward score comparison.
- Preserves duplicate warning counts via existing `benchmark.compare_audits`.
- Records missing or incomplete coverage and collection errors explicitly.
- Does **not** validate M00 signature claims even if fields say `signed: true`.
- Does **not** install packages, execute commands, SSH or modify evidence.
- A `quality_status=SUFFICIENT` indicates only that the **supplied metadata** is
  adequate for an offline descriptive comparison, not that it is authentic.
- Compare only after verifying M00 receipts and original evidence hashes.
- `NOT_DETECTED` is not proof that no regression occurred.

Future M00/M02 adapters must provide independently authenticated receipts,
complete and explicitly justified coverage, and non-replayed timestamps.
No adapter is implemented in this increment.
