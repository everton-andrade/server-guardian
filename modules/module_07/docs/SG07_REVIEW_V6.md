# SG07 — Archived evidence review (v0.3 increment)

The new `review_cli` reviews two SG07 baseline archives. It verifies the local
archive integrity before comparing findings, then creates `audit.json`,
`audit.html` and `manifest.json` with exclusive file creation. The report
is **not authenticated by M00**. This tool never runs Lynis, SSH or sudo.

An optional suppression policy has this schema:

```json
{"schema_version":"sg07-suppressions-1","suppressions":[{"warning":"exact warning text","approver":"client representative","reason":"business justification","expires_at":"2026-12-31T00:00:00Z"}]}
```

Suppressions apply only to *new warning notifications*, never the original
findings, regression status or immutable evidence. The review rejects cross-host
comparisons and altered archives. Comparisons with missing authorization,
execution attestations or coverage remain INCONCLUSIVE.

After M00 offers authorized operations, live receipts must be verified through
M00 public APIs before any audit is labeled remotely authenticated. The local
SHA-256 manifest alone cannot prove provenance or remote authenticity.
