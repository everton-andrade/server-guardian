# SG01 Block 01 — CLI dashboard

Read-only presentation layer using Rich. The fixture is deliberately marked as **simulated** and does not establish security posture, valid licensing, or an audited Lynis Hardening Index.

Run from the v0.3 project root:

```fish
python3 -m modules.module_01 --non-interactive --no-color
python3 -m modules.module_01
python3 -m pytest -q modules/module_01/tests
```

Use `--fixture PATH` for alternative test JSON of schema `sg01.dashboard.v1`. The JSON contract is internal to SG01 Block 01, not a shared contract with SG00/SG02/SG07/SG08. No privileged operations, hashes, signatures, or other modules are invoked.

Validation rejects unexpected fields, duplicate keys, invalid values, control characters, oversized files and symlinks to input fixtures. Non-interactive stdout is plain text with `--no-color`. Navigation: D dashboard, I server info, Q quit.

Future adapters require review of the public contracts from their source modules. Unknown values must remain unknown.

## Block 02 — SG02 inventory display

The optional `--inventory-json PATH` accepts a **pre-existing** JSON inventory in the
`modules.module_02.inventory.collect_inventory()` schema (`schema_version: "0.1"`).
It is not an API connection and does not execute the SG02 collector. JSON files
supplied from outside SG01 are labeled *authenticity not verified*. Only the
bundled example is labeled simulated. Collected values represent observations,
not attested facts. `supported_target` is displayed as *reported*, not verified.

```fish
python3 -m modules.module_01 --inventory-only --non-interactive --no-color
python3 -m modules.module_01 --inventory-json /path/to/inventory.json --inventory-only --no-color
python3 -m modules.module_01
```

In interactive mode, select **V** for inventory. JSON is size limited, requires
exact fields, and rejects duplicate keys, symlinks, nonregular files, control
characters, invalid timestamps and contradictory collection statuses. No file
is written or modified by the CLI.

## Block 03 — Risks and Hardening Index

Select **R** from the interactive menu, or use `--security-only` to print the
risk table and optional Hardening Index. The internal `sg01.security.v1` JSON
schema is a **presentation fixture**, not an SG07 or SG02 public contract.
No live connection is attempted. The packaged JSON is labeled simulated.

```fish
python3 -m modules.module_01 --security-only --no-color
python3 -m modules.module_01 --security-json /path/to/security.json --security-only --no-color
```

For externally supplied JSON, set `"source": "external_unverified"`. The UI
will label it as **AUTHENTICITY NOT VERIFIED**. The index may be either
`{"status": "unavailable", "value": null}` or
`{"status": "reported", "value": 0..100}`. A reported index is not an
attested Lynis result. Findings have `control_id`, `severity`
(critical/high/medium/low), `status` (open/resolved/inconclusive), and `summary`.
Only open findings contribute to severity counts; inconclusive findings are
reported separately. An empty list is **not** interpreted as a clean scan.

Untrusted input files are bounded to 128 KiB, reject symlinks and nonregular
files, duplicated JSON keys, unknown fields, control characters, invalid
values and duplicate control identifiers. Inputs are read-only.

## Blocks 04 and 05 — Comparison and operation history

Both screens are **presentation-only**. They do not execute operations,
collect data, write history, attest results, or independently verify evidence.

- `--comparison-only` shows a before/after comparison from bundled simulated
  security snapshots. Supply **both** `--before-json PATH --after-json PATH` to
  compare externally supplied `sg01.security.v1` JSON files. External files
  must declare `"source": "external_unverified"`.
- `--history-only` shows the simulated operation log; `--history-json PATH`
  loads external `sg01.history.v1` data, also declaring
  `"source": "external_unverified"`.
- Interactive keys **C** (comparison) and **H** (history) expose the same views.
- Index deltas are reported differences, **not** evidence of security improvement.
  Missing or inconclusive controls are classified inconclusive rather than
  credited as resolved. A regression is a reported state regression.
- `completed` in external operation JSON is displayed as **reported**, not
  authenticated. No operation is initiated, resumed, or polled.
- JSON validation rejects unknown schema fields, duplicate IDs/keys,
  unsafe control characters, malformed timezones, excessive size, and symlinks.

No shared SG00/SG02/SG07/SG08 contract is introduced by these additions.

## Blocks 06 and 07 — JSON presentation export and license status

The SG01 report is **not** an SG02 client report, SG00 signature, or certified
security audit. It contains allowlisted, validated presentation fields from
SG01 dashboard, security, history, and license data. The CLI never invokes SG08
licensing operations or reads activation secrets. Source labels are retained.

```fish
python3 -m modules.module_01 --export-json ./sg01-report.json --no-color
python3 -m modules.module_01 --license-only --no-color
python3 -m modules.module_01 --license-json /path/to/sg01-license-view.json --license-only --no-color
```

`--export-json` creates an exclusive `0600` report and a companion
`<report>.sha256` file, also mode `0600`. Neither file is overwritten; if
filesystem I/O fails during export, inspect the destination for partial output.
The SHA-256 is **integrity detection only**; an attacker who can replace both
files can replace the digest. There is no identity or authenticity validation.
Do not distribute these presentation files as cryptographically signed audit
reports. An external SG01 license fixture must declare `source` as
`external_unverified`. Its `active` status is only a reported status and
**must not authorize any privileged operation**. No SG08 public JSON contract
was available in the analysis package, so this adapter is intentionally SG01-only.

Select **L** interactively to see licensing. In batch mode use `--license-only`
or `--export-json` (export takes precedence over read-only display switches).

## Blocks 08–09 — UI self-check and SG02 inventory coverage

`--self-check` validates bundled sample JSON and exercises Rich views offline. This is a
local smoke check, not production homologation or cryptographic evidence verification.

`--inventory-json /path/to/sg02-inventory.json --sg02-summary --no-color`
reads a previously generated **SG02 inventory schema 0.1** file. No SG02 collector
is invoked. The screen counts `collected` versus incomplete observations, reports
provenance as `external_unverified`, and never claims authorization or authenticity.
Interactive option `A` displays the same coverage summary.


## Blocks 10–11 — SG07 presentation and read-only E2E

`--lynis-only` displays a **simulated** SG01 Lynis presentation fixture; `--read-only-e2e` validates and displays the SG02 inventory and SG01 Lynis fixture without collecting anything. `--lynis-json PATH` accepts only `sg01.lynis.presentation.v1`, **not** a native SG07 signed baseline. External JSON is never authenticated by SG01. A future SG07-owned contract adapter must be approved before using native SG07 artifacts. Neither command verifies signatures, authorizes hardening, or claims full end-to-end homologation.


## Blocks 12–13: provisional SG07 reader and readiness gate

`--sg07-analysis-json PATH --sg07-analysis-only` displays a narrow observed
SG07 analysis-summary shape (`archive_integrity`, `observations`). It is **not**
a formal SG07 public contract or signature verification. Data is untrusted.

`--integration-check` prints explicit integration gates. Its PASS means only
that read-only readiness classification worked; `E2E_HOMOLOGATION=BLOCKED`
remains true until a separate authorized E2E suite tests authorization,
execution, signed evidence and rollback. No external collectors are invoked.


## SG01 stages 14–15 — external declaration display and E2E plan

`--evidence-status-json PATH --evidence-status-only` displays a bounded,
strictly parsed `sg01-display-1` JSON. It does **not** verify authenticity.
`--e2e-plan` lists prerequisites that must be confirmed by independent SG00/
SG02/SG07/SG08 workflows. It **always blocks E2E homologation**, including
when every imported status says PASS. No SSH, sudo, license decisions,
cryptography, hardening, VM interaction, or rollback are performed.

The sample schema is SG01-internal. It is **not** a contract shared with SG00.

## SG01 steps 16–17: external verification declarations and audit overview

`--verification-result-json PATH --verification-result-only`: displays an external
claim with strict input validation. This is an SG01 display-only envelope, **not**
a public SG00 wire contract. No cryptographic verification is performed.

`--audit-overview`: combines previously supplied SG02 inventory, SG07 summary,
external verifier declaration and operation evidence declarations. All external
inputs remain **unauthenticated**. The E2E gate remains **BLOCKED**.

Commands are read-only; avoid including personal information in JSON files.


## SG01 steps 18–19: read-only audit import

Use `--audit-session --inventory-json PATH --sg07-analysis-json PATH --no-color` to display two existing JSON files. No commands are executed on the target. The SG02 inventory file must match schema 0.1; the SG07 analysis is a provisional summary adapter. Reported integrity is **not** authenticated; E2E remains BLOCKED.
