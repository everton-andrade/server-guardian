# Pastas de tools

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>tools até tools/usg_integration</summary>

```mermaid
flowchart TD
    D0["tools"]
    D1["saas"]
    D0 --> D1
    D2["training"]
    D1 --> D2
    D3["usg_integration"]
    D0 --> D3
```

</details>

- [tools](../../tools) — Acessar ferramentas de operação, validação e manutenção. **audit, labs, platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [tools/acceptance_matrix.py](../../tools/acceptance_matrix.py) → [companies/labs/sectors/acceptance/tools/acceptance_matrix.py](../../companies/labs/sectors/acceptance/tools/acceptance_matrix.py)
- [tools/artifact_sign.py](../../tools/artifact_sign.py) → [companies/audit/sectors/assurance/tools/artifact_sign.py](../../companies/audit/sectors/assurance/tools/artifact_sign.py)
- [tools/block_catalog.py](../../tools/block_catalog.py) → [companies/platform/sectors/control_plane/tools/block_catalog.py](../../companies/platform/sectors/control_plane/tools/block_catalog.py)
- [tools/client_views.py](../../tools/client_views.py) → [companies/platform/sectors/control_plane/tools/client_views.py](../../companies/platform/sectors/control_plane/tools/client_views.py)
- [tools/collect_homologation.py](../../tools/collect_homologation.py) → [companies/audit/sectors/assurance/tools/collect_homologation.py](../../companies/audit/sectors/assurance/tools/collect_homologation.py)
- [tools/concurrency_security.py](../../tools/concurrency_security.py) → [companies/platform/sectors/control_plane/tools/concurrency_security.py](../../companies/platform/sectors/control_plane/tools/concurrency_security.py)
- [tools/context_metrics.py](../../tools/context_metrics.py) → [companies/platform/sectors/control_plane/tools/context_metrics.py](../../companies/platform/sectors/control_plane/tools/context_metrics.py)
- [tools/contribute_control.py](../../tools/contribute_control.py) → [companies/platform/sectors/control_plane/tools/contribute_control.py](../../companies/platform/sectors/control_plane/tools/contribute_control.py)
- [tools/controller_auth.py](../../tools/controller_auth.py) → [companies/platform/sectors/control_plane/tools/controller_auth.py](../../companies/platform/sectors/control_plane/tools/controller_auth.py)
- [tools/dev_state.py](../../tools/dev_state.py) → [companies/platform/sectors/control_plane/tools/dev_state.py](../../companies/platform/sectors/control_plane/tools/dev_state.py)
- [tools/event_cli.py](../../tools/event_cli.py) → [companies/platform/sectors/control_plane/tools/event_cli.py](../../companies/platform/sectors/control_plane/tools/event_cli.py)
- [tools/event_monitor.py](../../tools/event_monitor.py) → [companies/platform/sectors/control_plane/tools/event_monitor.py](../../companies/platform/sectors/control_plane/tools/event_monitor.py)
- [tools/execution_campaign.py](../../tools/execution_campaign.py) → [companies/platform/sectors/control_plane/tools/execution_campaign.py](../../companies/platform/sectors/control_plane/tools/execution_campaign.py)
- [tools/fleet.py](../../tools/fleet.py) → [companies/platform/sectors/control_plane/tools/fleet.py](../../companies/platform/sectors/control_plane/tools/fleet.py)
- [tools/fleet_dashboard.py](../../tools/fleet_dashboard.py) → [companies/platform/sectors/control_plane/tools/fleet_dashboard.py](../../companies/platform/sectors/control_plane/tools/fleet_dashboard.py)
- [tools/fleet_enroll.py](../../tools/fleet_enroll.py) → [companies/platform/sectors/control_plane/tools/fleet_enroll.py](../../companies/platform/sectors/control_plane/tools/fleet_enroll.py)
- [tools/fleet_scheduler.py](../../tools/fleet_scheduler.py) → [companies/platform/sectors/control_plane/tools/fleet_scheduler.py](../../companies/platform/sectors/control_plane/tools/fleet_scheduler.py)
- [tools/governance_security.py](../../tools/governance_security.py) → [companies/platform/sectors/control_plane/tools/governance_security.py](../../companies/platform/sectors/control_plane/tools/governance_security.py)
- [tools/key_governance.py](../../tools/key_governance.py) → [companies/platform/sectors/control_plane/tools/key_governance.py](../../companies/platform/sectors/control_plane/tools/key_governance.py)
- [tools/lab.py](../../tools/lab.py) → [companies/labs/sectors/acceptance/tools/lab.py](../../companies/labs/sectors/acceptance/tools/lab.py)
- [tools/manifest_security.py](../../tools/manifest_security.py) → [companies/audit/sectors/assurance/tools/manifest_security.py](../../companies/audit/sectors/assurance/tools/manifest_security.py)
- [tools/module_contracts.py](../../tools/module_contracts.py) → [companies/platform/sectors/control_plane/tools/module_contracts.py](../../companies/platform/sectors/control_plane/tools/module_contracts.py)
- [tools/operator_flow.py](../../tools/operator_flow.py) → [companies/platform/sectors/control_plane/tools/operator_flow.py](../../companies/platform/sectors/control_plane/tools/operator_flow.py)
- [tools/p1_lab.py](../../tools/p1_lab.py) → [companies/labs/sectors/acceptance/tools/p1_lab.py](../../companies/labs/sectors/acceptance/tools/p1_lab.py)
- [tools/p2_agent_acceptance.py](../../tools/p2_agent_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_agent_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_agent_acceptance.py)
- [tools/p2_agent_entry.py](../../tools/p2_agent_entry.py) → [companies/platform/sectors/control_plane/tools/p2_agent_entry.py](../../companies/platform/sectors/control_plane/tools/p2_agent_entry.py)
- [tools/p2_attested_gateway.py](../../tools/p2_attested_gateway.py) → [companies/platform/sectors/control_plane/tools/p2_attested_gateway.py](../../companies/platform/sectors/control_plane/tools/p2_attested_gateway.py)
- [tools/p2_broker_acceptance.py](../../tools/p2_broker_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_broker_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_broker_acceptance.py)
- [tools/p2_contract_gate.py](../../tools/p2_contract_gate.py) → [companies/platform/sectors/control_plane/tools/p2_contract_gate.py](../../companies/platform/sectors/control_plane/tools/p2_contract_gate.py)
- [tools/p2_crash_acceptance.py](../../tools/p2_crash_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_crash_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_crash_acceptance.py)
- [tools/p2_crash_worker.py](../../tools/p2_crash_worker.py) → [companies/labs/sectors/acceptance/tools/p2_crash_worker.py](../../companies/labs/sectors/acceptance/tools/p2_crash_worker.py)
- [tools/p2_fixture_engine.py](../../tools/p2_fixture_engine.py) → [companies/labs/sectors/acceptance/tools/p2_fixture_engine.py](../../companies/labs/sectors/acceptance/tools/p2_fixture_engine.py)
- [tools/p2_privileged_broker.py](../../tools/p2_privileged_broker.py) → [companies/platform/sectors/control_plane/tools/p2_privileged_broker.py](../../companies/platform/sectors/control_plane/tools/p2_privileged_broker.py)
- [tools/p2_recovery_acceptance.py](../../tools/p2_recovery_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_recovery_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_recovery_acceptance.py)
- [tools/p2_remote_acceptance.py](../../tools/p2_remote_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_remote_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_remote_acceptance.py)
- [tools/p2_signed_acceptance.py](../../tools/p2_signed_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_signed_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_signed_acceptance.py)
- [tools/p2_signed_gateway.py](../../tools/p2_signed_gateway.py) → [companies/platform/sectors/control_plane/tools/p2_signed_gateway.py](../../companies/platform/sectors/control_plane/tools/p2_signed_gateway.py)
- [tools/p2_socket_acceptance.py](../../tools/p2_socket_acceptance.py) → [companies/labs/sectors/acceptance/tools/p2_socket_acceptance.py](../../companies/labs/sectors/acceptance/tools/p2_socket_acceptance.py)
- [tools/p2_socket_bridge.py](../../tools/p2_socket_bridge.py) → [companies/platform/sectors/control_plane/tools/p2_socket_bridge.py](../../companies/platform/sectors/control_plane/tools/p2_socket_bridge.py)
- [tools/p2_socket_client.py](../../tools/p2_socket_client.py) → [companies/platform/sectors/control_plane/tools/p2_socket_client.py](../../companies/platform/sectors/control_plane/tools/p2_socket_client.py)
- [tools/package_release.py](../../tools/package_release.py) → [companies/platform/sectors/control_plane/tools/package_release.py](../../companies/platform/sectors/control_plane/tools/package_release.py)
- [tools/pilot_feedback.py](../../tools/pilot_feedback.py) → [companies/platform/sectors/control_plane/tools/pilot_feedback.py](../../companies/platform/sectors/control_plane/tools/pilot_feedback.py)
- [tools/platform_check.py](../../tools/platform_check.py) → [companies/platform/sectors/control_plane/tools/platform_check.py](../../companies/platform/sectors/control_plane/tools/platform_check.py)
- [tools/project_intelligence.py](../../tools/project_intelligence.py) → [companies/platform/sectors/control_plane/tools/project_intelligence.py](../../companies/platform/sectors/control_plane/tools/project_intelligence.py)
- [tools/reboot_replay.py](../../tools/reboot_replay.py) → [companies/platform/sectors/control_plane/tools/reboot_replay.py](../../companies/platform/sectors/control_plane/tools/reboot_replay.py)
- [tools/release_identity.py](../../tools/release_identity.py) → [companies/platform/sectors/control_plane/tools/release_identity.py](../../companies/platform/sectors/control_plane/tools/release_identity.py)
- [tools/release_install.py](../../tools/release_install.py) → [companies/platform/sectors/control_plane/tools/release_install.py](../../companies/platform/sectors/control_plane/tools/release_install.py)
- [tools/remote_security.py](../../tools/remote_security.py) → [companies/platform/sectors/control_plane/tools/remote_security.py](../../companies/platform/sectors/control_plane/tools/remote_security.py)
- [tools/saas_checks.py](../../tools/saas_checks.py) → [companies/platform/sectors/control_plane/tools/saas_checks.py](../../companies/platform/sectors/control_plane/tools/saas_checks.py)
- [tools/security_boundaries.py](../../tools/security_boundaries.py) → [companies/platform/sectors/control_plane/tools/security_boundaries.py](../../companies/platform/sectors/control_plane/tools/security_boundaries.py)
- [tools/security_events.py](../../tools/security_events.py) → [companies/platform/sectors/control_plane/tools/security_events.py](../../companies/platform/sectors/control_plane/tools/security_events.py)
- [tools/setup_flow.py](../../tools/setup_flow.py) → [companies/platform/sectors/control_plane/tools/setup_flow.py](../../companies/platform/sectors/control_plane/tools/setup_flow.py)
- [tools/sg00_execution_policy.py](../../tools/sg00_execution_policy.py) → [companies/platform/sectors/control_plane/tools/sg00_execution_policy.py](../../companies/platform/sectors/control_plane/tools/sg00_execution_policy.py)
- [tools/sg00_hardening_cli.py](../../tools/sg00_hardening_cli.py) → [companies/platform/sectors/control_plane/tools/sg00_hardening_cli.py](../../companies/platform/sectors/control_plane/tools/sg00_hardening_cli.py)
- [tools/sg00_lynis_apt_install.py](../../tools/sg00_lynis_apt_install.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_apt_install.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_apt_install.py)
- [tools/sg00_lynis_apt_output_validate.py](../../tools/sg00_lynis_apt_output_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_apt_output_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_apt_output_validate.py)
- [tools/sg00_lynis_artifact_chunks.py](../../tools/sg00_lynis_artifact_chunks.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_artifact_chunks.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_artifact_chunks.py)
- [tools/sg00_lynis_backend.py](../../tools/sg00_lynis_backend.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_backend.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_backend.py)
- [tools/sg00_lynis_broker_receipts.py](../../tools/sg00_lynis_broker_receipts.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_broker_receipts.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_broker_receipts.py)
- [tools/sg00_lynis_contract.py](../../tools/sg00_lynis_contract.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_contract.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_contract.py)
- [tools/sg00_lynis_envelope.py](../../tools/sg00_lynis_envelope.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_envelope.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_envelope.py)
- [tools/sg00_lynis_executor.py](../../tools/sg00_lynis_executor.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_executor.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_executor.py)
- [tools/sg00_lynis_inspection.py](../../tools/sg00_lynis_inspection.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_inspection.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_inspection.py)
- [tools/sg00_lynis_install_policy.py](../../tools/sg00_lynis_install_policy.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_install_policy.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_install_policy.py)
- [tools/sg00_lynis_osrelease_validate.py](../../tools/sg00_lynis_osrelease_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_osrelease_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_osrelease_validate.py)
- [tools/sg00_lynis_p3b_validate.py](../../tools/sg00_lynis_p3b_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3b_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3b_validate.py)
- [tools/sg00_lynis_p3c_validate.py](../../tools/sg00_lynis_p3c_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3c_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3c_validate.py)
- [tools/sg00_lynis_p3d_acceptance.py](../../tools/sg00_lynis_p3d_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg00_lynis_p3d_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg00_lynis_p3d_acceptance.py)
- [tools/sg00_lynis_p3d_validate.py](../../tools/sg00_lynis_p3d_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3d_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3d_validate.py)
- [tools/sg00_lynis_p3ef_validate.py](../../tools/sg00_lynis_p3ef_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3ef_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3ef_validate.py)
- [tools/sg00_lynis_p3g_acceptance.py](../../tools/sg00_lynis_p3g_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg00_lynis_p3g_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg00_lynis_p3g_acceptance.py)
- [tools/sg00_lynis_p3g_probe.py](../../tools/sg00_lynis_p3g_probe.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_p3g_probe.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_p3g_probe.py)
- [tools/sg00_lynis_p3g_validate.py](../../tools/sg00_lynis_p3g_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3g_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3g_validate.py)
- [tools/sg00_lynis_p3h_acceptance.py](../../tools/sg00_lynis_p3h_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg00_lynis_p3h_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg00_lynis_p3h_acceptance.py)
- [tools/sg00_lynis_p3h_validate.py](../../tools/sg00_lynis_p3h_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3h_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3h_validate.py)
- [tools/sg00_lynis_p3i_validate.py](../../tools/sg00_lynis_p3i_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3i_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3i_validate.py)
- [tools/sg00_lynis_p3j_validate.py](../../tools/sg00_lynis_p3j_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_p3j_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_p3j_validate.py)
- [tools/sg00_lynis_provenance.py](../../tools/sg00_lynis_provenance.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_provenance.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_provenance.py)
- [tools/sg00_lynis_queue.py](../../tools/sg00_lynis_queue.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_queue.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_queue.py)
- [tools/sg00_lynis_runtime.py](../../tools/sg00_lynis_runtime.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_runtime.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_runtime.py)
- [tools/sg00_lynis_signed_policy.py](../../tools/sg00_lynis_signed_policy.py) → [companies/platform/sectors/control_plane/tools/sg00_lynis_signed_policy.py](../../companies/platform/sectors/control_plane/tools/sg00_lynis_signed_policy.py)
- [tools/sg00_lynis_validate.py](../../tools/sg00_lynis_validate.py) → [companies/audit/sectors/assurance/tools/sg00_lynis_validate.py](../../companies/audit/sectors/assurance/tools/sg00_lynis_validate.py)
- [tools/sg00_p2_receipt_socket_acceptance.py](../../tools/sg00_p2_receipt_socket_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg00_p2_receipt_socket_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg00_p2_receipt_socket_acceptance.py)
- [tools/sg00_p2_receipt_socket_unit.py](../../tools/sg00_p2_receipt_socket_unit.py) → [companies/platform/sectors/control_plane/tools/sg00_p2_receipt_socket_unit.py](../../companies/platform/sectors/control_plane/tools/sg00_p2_receipt_socket_unit.py)
- [tools/sg00_p2_receipt_validate.py](../../tools/sg00_p2_receipt_validate.py) → [companies/audit/sectors/assurance/tools/sg00_p2_receipt_validate.py](../../companies/audit/sectors/assurance/tools/sg00_p2_receipt_validate.py)
- [tools/sg00_sg02_validate.py](../../tools/sg00_sg02_validate.py) → [companies/audit/sectors/assurance/tools/sg00_sg02_validate.py](../../companies/audit/sectors/assurance/tools/sg00_sg02_validate.py)
- [tools/sg00_sysctl_acceptance.py](../../tools/sg00_sysctl_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg00_sysctl_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg00_sysctl_acceptance.py)
- [tools/sg00_sysctl_envelope.py](../../tools/sg00_sysctl_envelope.py) → [companies/platform/sectors/control_plane/tools/sg00_sysctl_envelope.py](../../companies/platform/sectors/control_plane/tools/sg00_sysctl_envelope.py)
- [tools/sg00_sysctl_runtime.py](../../tools/sg00_sysctl_runtime.py) → [companies/platform/sectors/control_plane/tools/sg00_sysctl_runtime.py](../../companies/platform/sectors/control_plane/tools/sg00_sysctl_runtime.py)
- [tools/sg00_sysctl_validate.py](../../tools/sg00_sysctl_validate.py) → [companies/audit/sectors/assurance/tools/sg00_sysctl_validate.py](../../companies/audit/sectors/assurance/tools/sg00_sysctl_validate.py)
- [tools/sg02_remote.py](../../tools/sg02_remote.py) → [companies/platform/sectors/control_plane/tools/sg02_remote.py](../../companies/platform/sectors/control_plane/tools/sg02_remote.py)
- [tools/sg02_remote_acceptance.py](../../tools/sg02_remote_acceptance.py) → [companies/labs/sectors/acceptance/tools/sg02_remote_acceptance.py](../../companies/labs/sectors/acceptance/tools/sg02_remote_acceptance.py)
- [tools/stage11_12_lab.py](../../tools/stage11_12_lab.py) → [companies/labs/sectors/acceptance/tools/stage11_12_lab.py](../../companies/labs/sectors/acceptance/tools/stage11_12_lab.py)
- [tools/stage13_14_lab.py](../../tools/stage13_14_lab.py) → [companies/labs/sectors/acceptance/tools/stage13_14_lab.py](../../companies/labs/sectors/acceptance/tools/stage13_14_lab.py)
- [tools/stage15_acceptance.py](../../tools/stage15_acceptance.py) → [companies/labs/sectors/acceptance/tools/stage15_acceptance.py](../../companies/labs/sectors/acceptance/tools/stage15_acceptance.py)
- [tools/stage9_10_lab.py](../../tools/stage9_10_lab.py) → [companies/labs/sectors/acceptance/tools/stage9_10_lab.py](../../companies/labs/sectors/acceptance/tools/stage9_10_lab.py)
- [tools/transaction_lab.py](../../tools/transaction_lab.py) → [companies/labs/sectors/acceptance/tools/transaction_lab.py](../../companies/labs/sectors/acceptance/tools/transaction_lab.py)
- [tools/transport_evidence.py](../../tools/transport_evidence.py) → [companies/audit/sectors/assurance/tools/transport_evidence.py](../../companies/audit/sectors/assurance/tools/transport_evidence.py)
- [tools/validate_homologation.py](../../tools/validate_homologation.py) → [companies/audit/sectors/assurance/tools/validate_homologation.py](../../companies/audit/sectors/assurance/tools/validate_homologation.py)

</details>


## saas

- [tools/saas](../../tools/saas) — Operar serviços e organizações. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [tools/saas/__init__.py](../../tools/saas/__init__.py) → [companies/platform/sectors/saas/tools/saas/_package.py](../../companies/platform/sectors/saas/tools/saas/_package.py)
- [tools/saas/access_checks.py](../../tools/saas/access_checks.py) → [companies/platform/sectors/saas/tools/saas/access_checks.py](../../companies/platform/sectors/saas/tools/saas/access_checks.py)
- [tools/saas/access_review.py](../../tools/saas/access_review.py) → [companies/platform/sectors/saas/tools/saas/access_review.py](../../companies/platform/sectors/saas/tools/saas/access_review.py)
- [tools/saas/authentication.py](../../tools/saas/authentication.py) → [companies/platform/sectors/saas/tools/saas/authentication.py](../../companies/platform/sectors/saas/tools/saas/authentication.py)
- [tools/saas/cli.py](../../tools/saas/cli.py) → [companies/platform/sectors/saas/tools/saas/cli.py](../../companies/platform/sectors/saas/tools/saas/cli.py)
- [tools/saas/cli_operations.py](../../tools/saas/cli_operations.py) → [companies/platform/sectors/saas/tools/saas/cli_operations.py](../../companies/platform/sectors/saas/tools/saas/cli_operations.py)
- [tools/saas/diagnostic_policy.py](../../tools/saas/diagnostic_policy.py) → [companies/platform/sectors/saas/tools/saas/diagnostic_policy.py](../../companies/platform/sectors/saas/tools/saas/diagnostic_policy.py)
- [tools/saas/diagnostic_view.py](../../tools/saas/diagnostic_view.py) → [companies/platform/sectors/saas/tools/saas/diagnostic_view.py](../../companies/platform/sectors/saas/tools/saas/diagnostic_view.py)
- [tools/saas/local_diagnostics.py](../../tools/saas/local_diagnostics.py) → [companies/platform/sectors/saas/tools/saas/local_diagnostics.py](../../companies/platform/sectors/saas/tools/saas/local_diagnostics.py)
- [tools/saas/machines.py](../../tools/saas/machines.py) → [companies/platform/sectors/saas/tools/saas/machines.py](../../companies/platform/sectors/saas/tools/saas/machines.py)
- [tools/saas/models.py](../../tools/saas/models.py) → [companies/platform/sectors/saas/tools/saas/models.py](../../companies/platform/sectors/saas/tools/saas/models.py)
- [tools/saas/monitor.py](../../tools/saas/monitor.py) → [companies/platform/sectors/saas/tools/saas/monitor.py](../../companies/platform/sectors/saas/tools/saas/monitor.py)
- [tools/saas/operations_schema.py](../../tools/saas/operations_schema.py) → [companies/platform/sectors/saas/tools/saas/operations_schema.py](../../companies/platform/sectors/saas/tools/saas/operations_schema.py)
- [tools/saas/recovery_check.py](../../tools/saas/recovery_check.py) → [companies/platform/sectors/saas/tools/saas/recovery_check.py](../../companies/platform/sectors/saas/tools/saas/recovery_check.py)
- [tools/saas/remote_adapter.py](../../tools/saas/remote_adapter.py) → [companies/platform/sectors/saas/tools/saas/remote_adapter.py](../../companies/platform/sectors/saas/tools/saas/remote_adapter.py)
- [tools/saas/reports.py](../../tools/saas/reports.py) → [companies/platform/sectors/saas/tools/saas/reports.py](../../companies/platform/sectors/saas/tools/saas/reports.py)
- [tools/saas/rollouts.py](../../tools/saas/rollouts.py) → [companies/platform/sectors/saas/tools/saas/rollouts.py](../../companies/platform/sectors/saas/tools/saas/rollouts.py)
- [tools/saas/service.py](../../tools/saas/service.py) → [companies/platform/sectors/saas/tools/saas/service.py](../../companies/platform/sectors/saas/tools/saas/service.py)
- [tools/saas/storage.py](../../tools/saas/storage.py) → [companies/platform/sectors/saas/tools/saas/storage.py](../../companies/platform/sectors/saas/tools/saas/storage.py)

</details>

- [tools/saas/training](../../tools/saas/training) — Preparar e avaliar exercícios educativos. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [tools/saas/training/__init__.py](../../tools/saas/training/__init__.py) → [companies/platform/sectors/people/tools/saas/training/_package.py](../../companies/platform/sectors/people/tools/saas/training/_package.py)
- [tools/saas/training/cli.py](../../tools/saas/training/cli.py) → [companies/platform/sectors/people/tools/saas/training/cli.py](../../companies/platform/sectors/people/tools/saas/training/cli.py)
- [tools/saas/training/comparison.py](../../tools/saas/training/comparison.py) → [companies/platform/sectors/people/tools/saas/training/comparison.py](../../companies/platform/sectors/people/tools/saas/training/comparison.py)
- [tools/saas/training/exercises.py](../../tools/saas/training/exercises.py) → [companies/platform/sectors/people/tools/saas/training/exercises.py](../../companies/platform/sectors/people/tools/saas/training/exercises.py)
- [tools/saas/training/mail.py](../../tools/saas/training/mail.py) → [companies/platform/sectors/people/tools/saas/training/mail.py](../../companies/platform/sectors/people/tools/saas/training/mail.py)
- [tools/saas/training/privacy.py](../../tools/saas/training/privacy.py) → [companies/platform/sectors/people/tools/saas/training/privacy.py](../../companies/platform/sectors/people/tools/saas/training/privacy.py)
- [tools/saas/training/reports.py](../../tools/saas/training/reports.py) → [companies/platform/sectors/people/tools/saas/training/reports.py](../../companies/platform/sectors/people/tools/saas/training/reports.py)
- [tools/saas/training/schema.py](../../tools/saas/training/schema.py) → [companies/platform/sectors/people/tools/saas/training/schema.py](../../companies/platform/sectors/people/tools/saas/training/schema.py)
- [tools/saas/training/service.py](../../tools/saas/training/service.py) → [companies/platform/sectors/people/tools/saas/training/service.py](../../companies/platform/sectors/people/tools/saas/training/service.py)
- [tools/saas/training/validation.py](../../tools/saas/training/validation.py) → [companies/platform/sectors/people/tools/saas/training/validation.py](../../companies/platform/sectors/people/tools/saas/training/validation.py)
- [tools/saas/training/web.py](../../tools/saas/training/web.py) → [companies/platform/sectors/people/tools/saas/training/web.py](../../companies/platform/sectors/people/tools/saas/training/web.py)
- [tools/saas/training/web_views.py](../../tools/saas/training/web_views.py) → [companies/platform/sectors/people/tools/saas/training/web_views.py](../../companies/platform/sectors/people/tools/saas/training/web_views.py)
- [tools/saas/training/worker.py](../../tools/saas/training/worker.py) → [companies/platform/sectors/people/tools/saas/training/worker.py](../../companies/platform/sectors/people/tools/saas/training/worker.py)

</details>


## usg_integration

- [tools/usg_integration](../../tools/usg_integration) — Preparar e importar avaliações USG. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [tools/usg_integration/__init__.py](../../tools/usg_integration/__init__.py) → [companies/platform/sectors/control_plane/tools/usg_integration/_package.py](../../companies/platform/sectors/control_plane/tools/usg_integration/_package.py)
- [tools/usg_integration/adapter.py](../../tools/usg_integration/adapter.py) → [companies/platform/sectors/control_plane/tools/usg_integration/adapter.py](../../companies/platform/sectors/control_plane/tools/usg_integration/adapter.py)
- [tools/usg_integration/model.py](../../tools/usg_integration/model.py) → [companies/platform/sectors/control_plane/tools/usg_integration/model.py](../../companies/platform/sectors/control_plane/tools/usg_integration/model.py)
- [tools/usg_integration/parser.py](../../tools/usg_integration/parser.py) → [companies/platform/sectors/control_plane/tools/usg_integration/parser.py](../../companies/platform/sectors/control_plane/tools/usg_integration/parser.py)
- [tools/usg_integration/planning.py](../../tools/usg_integration/planning.py) → [companies/platform/sectors/control_plane/tools/usg_integration/planning.py](../../companies/platform/sectors/control_plane/tools/usg_integration/planning.py)
- [tools/usg_integration/report.py](../../tools/usg_integration/report.py) → [companies/platform/sectors/control_plane/tools/usg_integration/report.py](../../companies/platform/sectors/control_plane/tools/usg_integration/report.py)
- [tools/usg_integration/store.py](../../tools/usg_integration/store.py) → [companies/platform/sectors/control_plane/tools/usg_integration/store.py](../../companies/platform/sectors/control_plane/tools/usg_integration/store.py)

</details>
