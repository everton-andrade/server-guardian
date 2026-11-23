# SG03 — Kernel baseline (read-only increment)

Six initial controls KRN-001..KRN-006; local procfs reads only.

**Policy conflict:** existing `policies/catalog.py` defines
`SG-03-KPTR: kernel.kptr_restrict=2`, whereas the observed VM's
KRN-002 baseline uses `1`. This increment does not change that
policy, does not authorize `apply`, and does not claim SG03 compliance
with the existing KPTR policy. Owner review is required before
reconciliation or any write.

`post_reboot_verified=false` reports that the *automated assessment*
did not perform a reboot check; prior operator-observed reboot does
not become cryptographically attested evidence.

The CLI reads local `/proc/sys` and emits an unsigned JSON result.
Exit status 0 means six runtime values match this profile, not
full security compliance; 1 means any missing, errored, or deviating
observation. No actual persistence analysis, signature validation,
authorization, broker invocation, hardening, or rollback is provided.
