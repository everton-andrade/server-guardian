# Server Guardian Module 03 / Block 01

Diagnostic and planning only. **No mutation, broker invocation, signatures, or privileged operations.**
This archive contains only files beneath `modules/module_03/`.

## Install
From the existing project root, inspect the archive and extract preserving paths:

```bash
unzip -l sg-module03-block01.zip
unzip -n sg-module03-block01.zip
```

`-n` avoids overwriting pre-existing files. No changes to Module 00, Module 02 or `lab.sh`.

## Offline homologation (single command)

```bash
bash modules/module_03/homologate.sh
```

Expected `SG03_BLOCK01=PASS read_only=yes mutations=no` and all tests passing.

## Inspect a host (read-only)

Provide an **SG02 inventory JSON** with `schema_version=0.1`,
`observations.distribution`, `version`, `kernel`, `architecture` in SG02 field envelopes,
and `supported_target`. Then run:

```bash
python3 -m modules.module_03 --inventory /path/to/sg02-inventory.json > sg03-plan.json
```

The output is an **unsigned report**, not Module 00 attested evidence. The stdout
redirection above creates a report on the controller machine; no system configuration
is changed. To inspect test fixtures, `--proc-root` is available.

## Policies and gates

- Only Ubuntu 22.04 is currently flagged `supported_target` by SG02's provided collector.
- All networking/forwarding, IPv6, ptrace and spoofing proposals require manual
  applicability review even for a supported target.
- General `kernel.kptr_restrict` and `kernel.dmesg_restrict` discrepancies are only
  recommendations, not execution approvals.
- No sysctl policy assertion is a universally safe setting.
- The Module 00 contract explicitly distinguishes planning from authorization for apply.
- No persistent configuration, effective-vs-persistent reconciliation, or verified
  remote inventory source is implemented in this increment.
- For sensitive hosts, prefer the remote signed SG02 inventory workflow before relying
  on applicability results. Source signatures are not checked in this increment.

## Recovery

Only delete `modules/module_03/` files introduced by this increment after confirming
there were no previously installed versions. No Linux rollback is needed: Block 01 never
alters OS settings. Output JSON files created by shell redirection may be removed separately.

## Next steps / Module 00 approvals

For Block 02, agree an explicitly enumerated broker contract for sysctl write,
backup+rollback+verification, operation authorization and signed receipts. Never reuse
`ALLOW_PLANNING` as permission to mutate real `/proc/sys` or `/etc/sysctl.d`.
