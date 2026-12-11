# Pastas de modules

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>modules até modules/module_03/evidence</summary>

```mermaid
flowchart TD
    D0["modules"]
    D1["module_01"]
    D0 --> D1
    D2["adapters"]
    D1 --> D2
    D3["cli"]
    D1 --> D3
    D4["fixtures"]
    D1 --> D4
    D5["models"]
    D1 --> D5
    D6["reports"]
    D1 --> D6
    D7["tests"]
    D1 --> D7
    D8["views"]
    D1 --> D8
    D9["module_02"]
    D0 --> D9
    D10["adapters"]
    D9 --> D10
    D11["evidence"]
    D9 --> D11
    D12["tests"]
    D9 --> D12
    D13["module_03"]
    D0 --> D13
    D14["adapters"]
    D13 --> D14
    D15["block02"]
    D13 --> D15
    D16["detectors"]
    D13 --> D16
    D17["evidence"]
    D13 --> D17
```

</details>

<details><summary>modules/module_03/kernel_baseline até modules/module_08/revocation</summary>

```mermaid
flowchart TD
    D0["modules"]
    D13["module_03"]
    D0 --> D13
    D18["kernel_baseline"]
    D13 --> D18
    D19["planners"]
    D13 --> D19
    D20["policies"]
    D13 --> D20
    D21["privileged_read"]
    D13 --> D21
    D22["tests"]
    D13 --> D22
    D23["module_07"]
    D0 --> D23
    D24["docs"]
    D23 --> D24
    D25["tests"]
    D23 --> D25
    D26["fixtures"]
    D25 --> D26
    D27["module_08"]
    D0 --> D27
    D28["activation"]
    D27 --> D28
    D29["adapters"]
    D27 --> D29
    D30["contracts"]
    D27 --> D30
    D31["crypto"]
    D27 --> D31
    D32["distribution"]
    D27 --> D32
    D33["docs"]
    D27 --> D33
    D34["renewal"]
    D27 --> D34
    D35["revocation"]
    D27 --> D35
```

</details>

<details><summary>modules/module_08/servers até modules/module_08/validation</summary>

```mermaid
flowchart TD
    D0["modules"]
    D27["module_08"]
    D0 --> D27
    D36["servers"]
    D27 --> D36
    D37["tests"]
    D27 --> D37
    D38["validation"]
    D27 --> D38
```

</details>

- [modules](../../modules) — Consultar módulos numerados e seus pontos de compatibilidade. **audit, commerce, platform**.

## module_01

- [modules/module_01](../../modules/module_01) — Apresentação e modelos. **commerce, platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/__init__.py](../../modules/module_01/__init__.py) → [companies/platform/sectors/interface/modules/module_01/_package.py](../../companies/platform/sectors/interface/modules/module_01/_package.py)
- [modules/module_01/__main__.py](../../modules/module_01/__main__.py) → [companies/platform/sectors/interface/modules/module_01/__main__.py](../../companies/platform/sectors/interface/modules/module_01/__main__.py)

</details>

- [modules/module_01/adapters](../../modules/module_01/adapters) — Adaptar entradas e integrações do módulo. **commerce, platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/adapters/__init__.py](../../modules/module_01/adapters/__init__.py) → [companies/platform/sectors/interface/modules/module_01/adapters/_package.py](../../companies/platform/sectors/interface/modules/module_01/adapters/_package.py)
- [modules/module_01/adapters/evidence_status.py](../../modules/module_01/adapters/evidence_status.py) → [companies/platform/sectors/interface/modules/module_01/adapters/evidence_status.py](../../companies/platform/sectors/interface/modules/module_01/adapters/evidence_status.py)
- [modules/module_01/adapters/history_json.py](../../modules/module_01/adapters/history_json.py) → [companies/platform/sectors/interface/modules/module_01/adapters/history_json.py](../../companies/platform/sectors/interface/modules/module_01/adapters/history_json.py)
- [modules/module_01/adapters/inventory_json.py](../../modules/module_01/adapters/inventory_json.py) → [companies/platform/sectors/interface/modules/module_01/adapters/inventory_json.py](../../companies/platform/sectors/interface/modules/module_01/adapters/inventory_json.py)
- [modules/module_01/adapters/json_fixture.py](../../modules/module_01/adapters/json_fixture.py) → [companies/platform/sectors/interface/modules/module_01/adapters/json_fixture.py](../../companies/platform/sectors/interface/modules/module_01/adapters/json_fixture.py)
- [modules/module_01/adapters/license_json.py](../../modules/module_01/adapters/license_json.py) → [companies/commerce/sectors/license_presentation/modules/module_01/adapters/license_json.py](../../companies/commerce/sectors/license_presentation/modules/module_01/adapters/license_json.py)
- [modules/module_01/adapters/lynis_json.py](../../modules/module_01/adapters/lynis_json.py) → [companies/platform/sectors/interface/modules/module_01/adapters/lynis_json.py](../../companies/platform/sectors/interface/modules/module_01/adapters/lynis_json.py)
- [modules/module_01/adapters/native_sources.py](../../modules/module_01/adapters/native_sources.py) → [companies/platform/sectors/interface/modules/module_01/adapters/native_sources.py](../../companies/platform/sectors/interface/modules/module_01/adapters/native_sources.py)
- [modules/module_01/adapters/security_json.py](../../modules/module_01/adapters/security_json.py) → [companies/platform/sectors/interface/modules/module_01/adapters/security_json.py](../../companies/platform/sectors/interface/modules/module_01/adapters/security_json.py)
- [modules/module_01/adapters/self_check.py](../../modules/module_01/adapters/self_check.py) → [companies/platform/sectors/interface/modules/module_01/adapters/self_check.py](../../companies/platform/sectors/interface/modules/module_01/adapters/self_check.py)
- [modules/module_01/adapters/sg07_analysis.py](../../modules/module_01/adapters/sg07_analysis.py) → [companies/platform/sectors/interface/modules/module_01/adapters/sg07_analysis.py](../../companies/platform/sectors/interface/modules/module_01/adapters/sg07_analysis.py)
- [modules/module_01/adapters/source_contract_json.py](../../modules/module_01/adapters/source_contract_json.py) → [companies/platform/sectors/interface/modules/module_01/adapters/source_contract_json.py](../../companies/platform/sectors/interface/modules/module_01/adapters/source_contract_json.py)
- [modules/module_01/adapters/verification_result.py](../../modules/module_01/adapters/verification_result.py) → [companies/platform/sectors/interface/modules/module_01/adapters/verification_result.py](../../companies/platform/sectors/interface/modules/module_01/adapters/verification_result.py)

</details>

- [modules/module_01/cli](../../modules/module_01/cli) — Receber comandos do operador. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/cli/__init__.py](../../modules/module_01/cli/__init__.py) → [companies/platform/sectors/interface/modules/module_01/cli/_package.py](../../companies/platform/sectors/interface/modules/module_01/cli/_package.py)
- [modules/module_01/cli/application.py](../../modules/module_01/cli/application.py) → [companies/platform/sectors/interface/modules/module_01/cli/application.py](../../companies/platform/sectors/interface/modules/module_01/cli/application.py)
- [modules/module_01/cli/arguments.py](../../modules/module_01/cli/arguments.py) → [companies/platform/sectors/interface/modules/module_01/cli/arguments.py](../../companies/platform/sectors/interface/modules/module_01/cli/arguments.py)
- [modules/module_01/cli/main.py](../../modules/module_01/cli/main.py) → [companies/platform/sectors/interface/modules/module_01/cli/main.py](../../companies/platform/sectors/interface/modules/module_01/cli/main.py)
- [modules/module_01/cli/navigation.py](../../modules/module_01/cli/navigation.py) → [companies/platform/sectors/interface/modules/module_01/cli/navigation.py](../../companies/platform/sectors/interface/modules/module_01/cli/navigation.py)

</details>

- [modules/module_01/fixtures](../../modules/module_01/fixtures) — Fornecer dados controlados de teste. **platform**.
- [modules/module_01/models](../../modules/module_01/models) — Representar dados do domínio. **commerce, platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/models/__init__.py](../../modules/module_01/models/__init__.py) → [companies/platform/sectors/interface/modules/module_01/models/_package.py](../../companies/platform/sectors/interface/modules/module_01/models/_package.py)
- [modules/module_01/models/audit_overview.py](../../modules/module_01/models/audit_overview.py) → [companies/platform/sectors/interface/modules/module_01/models/audit_overview.py](../../companies/platform/sectors/interface/modules/module_01/models/audit_overview.py)
- [modules/module_01/models/audit_session.py](../../modules/module_01/models/audit_session.py) → [companies/platform/sectors/interface/modules/module_01/models/audit_session.py](../../companies/platform/sectors/interface/modules/module_01/models/audit_session.py)
- [modules/module_01/models/comparison.py](../../modules/module_01/models/comparison.py) → [companies/platform/sectors/interface/modules/module_01/models/comparison.py](../../companies/platform/sectors/interface/modules/module_01/models/comparison.py)
- [modules/module_01/models/dashboard.py](../../modules/module_01/models/dashboard.py) → [companies/platform/sectors/interface/modules/module_01/models/dashboard.py](../../companies/platform/sectors/interface/modules/module_01/models/dashboard.py)
- [modules/module_01/models/e2e_plan.py](../../modules/module_01/models/e2e_plan.py) → [companies/platform/sectors/interface/modules/module_01/models/e2e_plan.py](../../companies/platform/sectors/interface/modules/module_01/models/e2e_plan.py)
- [modules/module_01/models/history.py](../../modules/module_01/models/history.py) → [companies/platform/sectors/interface/modules/module_01/models/history.py](../../companies/platform/sectors/interface/modules/module_01/models/history.py)
- [modules/module_01/models/integration_check.py](../../modules/module_01/models/integration_check.py) → [companies/platform/sectors/interface/modules/module_01/models/integration_check.py](../../companies/platform/sectors/interface/modules/module_01/models/integration_check.py)
- [modules/module_01/models/inventory.py](../../modules/module_01/models/inventory.py) → [companies/platform/sectors/interface/modules/module_01/models/inventory.py](../../companies/platform/sectors/interface/modules/module_01/models/inventory.py)
- [modules/module_01/models/inventory_assurance.py](../../modules/module_01/models/inventory_assurance.py) → [companies/platform/sectors/interface/modules/module_01/models/inventory_assurance.py](../../companies/platform/sectors/interface/modules/module_01/models/inventory_assurance.py)
- [modules/module_01/models/license.py](../../modules/module_01/models/license.py) → [companies/commerce/sectors/license_presentation/modules/module_01/models/license.py](../../companies/commerce/sectors/license_presentation/modules/module_01/models/license.py)
- [modules/module_01/models/live_readiness.py](../../modules/module_01/models/live_readiness.py) → [companies/platform/sectors/interface/modules/module_01/models/live_readiness.py](../../companies/platform/sectors/interface/modules/module_01/models/live_readiness.py)
- [modules/module_01/models/lynis.py](../../modules/module_01/models/lynis.py) → [companies/platform/sectors/interface/modules/module_01/models/lynis.py](../../companies/platform/sectors/interface/modules/module_01/models/lynis.py)
- [modules/module_01/models/security.py](../../modules/module_01/models/security.py) → [companies/platform/sectors/interface/modules/module_01/models/security.py](../../companies/platform/sectors/interface/modules/module_01/models/security.py)
- [modules/module_01/models/source_contract.py](../../modules/module_01/models/source_contract.py) → [companies/platform/sectors/interface/modules/module_01/models/source_contract.py](../../companies/platform/sectors/interface/modules/module_01/models/source_contract.py)

</details>

- [modules/module_01/reports](../../modules/module_01/reports) — Gerar ou guardar relatórios. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/reports/__init__.py](../../modules/module_01/reports/__init__.py) → [companies/platform/sectors/interface/modules/module_01/reports/_package.py](../../companies/platform/sectors/interface/modules/module_01/reports/_package.py)
- [modules/module_01/reports/json_export.py](../../modules/module_01/reports/json_export.py) → [companies/platform/sectors/interface/modules/module_01/reports/json_export.py](../../companies/platform/sectors/interface/modules/module_01/reports/json_export.py)

</details>

- [modules/module_01/tests](../../modules/module_01/tests) — Verificar comportamento, isolamento, integração e recuperação. **platform**.
- [modules/module_01/views](../../modules/module_01/views) — Exibir resultados. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_01/views/__init__.py](../../modules/module_01/views/__init__.py) → [companies/platform/sectors/interface/modules/module_01/views/_package.py](../../companies/platform/sectors/interface/modules/module_01/views/_package.py)
- [modules/module_01/views/audit_overview.py](../../modules/module_01/views/audit_overview.py) → [companies/platform/sectors/interface/modules/module_01/views/audit_overview.py](../../companies/platform/sectors/interface/modules/module_01/views/audit_overview.py)
- [modules/module_01/views/audit_session.py](../../modules/module_01/views/audit_session.py) → [companies/platform/sectors/interface/modules/module_01/views/audit_session.py](../../companies/platform/sectors/interface/modules/module_01/views/audit_session.py)
- [modules/module_01/views/comparison.py](../../modules/module_01/views/comparison.py) → [companies/platform/sectors/interface/modules/module_01/views/comparison.py](../../companies/platform/sectors/interface/modules/module_01/views/comparison.py)
- [modules/module_01/views/dashboard.py](../../modules/module_01/views/dashboard.py) → [companies/platform/sectors/interface/modules/module_01/views/dashboard.py](../../companies/platform/sectors/interface/modules/module_01/views/dashboard.py)
- [modules/module_01/views/e2e.py](../../modules/module_01/views/e2e.py) → [companies/platform/sectors/interface/modules/module_01/views/e2e.py](../../companies/platform/sectors/interface/modules/module_01/views/e2e.py)
- [modules/module_01/views/e2e_plan.py](../../modules/module_01/views/e2e_plan.py) → [companies/platform/sectors/interface/modules/module_01/views/e2e_plan.py](../../companies/platform/sectors/interface/modules/module_01/views/e2e_plan.py)
- [modules/module_01/views/evidence_status.py](../../modules/module_01/views/evidence_status.py) → [companies/platform/sectors/interface/modules/module_01/views/evidence_status.py](../../companies/platform/sectors/interface/modules/module_01/views/evidence_status.py)
- [modules/module_01/views/history.py](../../modules/module_01/views/history.py) → [companies/platform/sectors/interface/modules/module_01/views/history.py](../../companies/platform/sectors/interface/modules/module_01/views/history.py)
- [modules/module_01/views/integration_check.py](../../modules/module_01/views/integration_check.py) → [companies/platform/sectors/interface/modules/module_01/views/integration_check.py](../../companies/platform/sectors/interface/modules/module_01/views/integration_check.py)
- [modules/module_01/views/inventory.py](../../modules/module_01/views/inventory.py) → [companies/platform/sectors/interface/modules/module_01/views/inventory.py](../../companies/platform/sectors/interface/modules/module_01/views/inventory.py)
- [modules/module_01/views/inventory_assurance.py](../../modules/module_01/views/inventory_assurance.py) → [companies/platform/sectors/interface/modules/module_01/views/inventory_assurance.py](../../companies/platform/sectors/interface/modules/module_01/views/inventory_assurance.py)
- [modules/module_01/views/license.py](../../modules/module_01/views/license.py) → [companies/platform/sectors/interface/modules/module_01/views/license.py](../../companies/platform/sectors/interface/modules/module_01/views/license.py)
- [modules/module_01/views/live_readiness.py](../../modules/module_01/views/live_readiness.py) → [companies/platform/sectors/interface/modules/module_01/views/live_readiness.py](../../companies/platform/sectors/interface/modules/module_01/views/live_readiness.py)
- [modules/module_01/views/lynis.py](../../modules/module_01/views/lynis.py) → [companies/platform/sectors/interface/modules/module_01/views/lynis.py](../../companies/platform/sectors/interface/modules/module_01/views/lynis.py)
- [modules/module_01/views/security.py](../../modules/module_01/views/security.py) → [companies/platform/sectors/interface/modules/module_01/views/security.py](../../companies/platform/sectors/interface/modules/module_01/views/security.py)
- [modules/module_01/views/sg07_analysis.py](../../modules/module_01/views/sg07_analysis.py) → [companies/platform/sectors/interface/modules/module_01/views/sg07_analysis.py](../../companies/platform/sectors/interface/modules/module_01/views/sg07_analysis.py)
- [modules/module_01/views/source_contract.py](../../modules/module_01/views/source_contract.py) → [companies/platform/sectors/interface/modules/module_01/views/source_contract.py](../../companies/platform/sectors/interface/modules/module_01/views/source_contract.py)
- [modules/module_01/views/verification_result.py](../../modules/module_01/views/verification_result.py) → [companies/platform/sectors/interface/modules/module_01/views/verification_result.py](../../companies/platform/sectors/interface/modules/module_01/views/verification_result.py)

</details>


## module_02

- [modules/module_02](../../modules/module_02) — Diagnóstico de inventário. **audit**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_02/__init__.py](../../modules/module_02/__init__.py) → [companies/audit/sectors/diagnostics/modules/module_02/_package.py](../../companies/audit/sectors/diagnostics/modules/module_02/_package.py)
- [modules/module_02/__main__.py](../../modules/module_02/__main__.py) → [companies/audit/sectors/diagnostics/modules/module_02/__main__.py](../../companies/audit/sectors/diagnostics/modules/module_02/__main__.py)
- [modules/module_02/access_validation.py](../../modules/module_02/access_validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/access_validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/access_validation.py)
- [modules/module_02/assurance.py](../../modules/module_02/assurance.py) → [companies/audit/sectors/diagnostics/modules/module_02/assurance.py](../../companies/audit/sectors/diagnostics/modules/module_02/assurance.py)
- [modules/module_02/change_correlation.py](../../modules/module_02/change_correlation.py) → [companies/audit/sectors/diagnostics/modules/module_02/change_correlation.py](../../companies/audit/sectors/diagnostics/modules/module_02/change_correlation.py)
- [modules/module_02/client_evidence.py](../../modules/module_02/client_evidence.py) → [companies/audit/sectors/diagnostics/modules/module_02/client_evidence.py](../../companies/audit/sectors/diagnostics/modules/module_02/client_evidence.py)
- [modules/module_02/client_final.py](../../modules/module_02/client_final.py) → [companies/audit/sectors/diagnostics/modules/module_02/client_final.py](../../companies/audit/sectors/diagnostics/modules/module_02/client_final.py)
- [modules/module_02/client_report.py](../../modules/module_02/client_report.py) → [companies/audit/sectors/diagnostics/modules/module_02/client_report.py](../../companies/audit/sectors/diagnostics/modules/module_02/client_report.py)
- [modules/module_02/comparison.py](../../modules/module_02/comparison.py) → [companies/audit/sectors/diagnostics/modules/module_02/comparison.py](../../companies/audit/sectors/diagnostics/modules/module_02/comparison.py)
- [modules/module_02/compatibility.py](../../modules/module_02/compatibility.py) → [companies/audit/sectors/diagnostics/modules/module_02/compatibility.py](../../companies/audit/sectors/diagnostics/modules/module_02/compatibility.py)
- [modules/module_02/consolidated.py](../../modules/module_02/consolidated.py) → [companies/audit/sectors/diagnostics/modules/module_02/consolidated.py](../../companies/audit/sectors/diagnostics/modules/module_02/consolidated.py)
- [modules/module_02/contracts.py](../../modules/module_02/contracts.py) → [companies/audit/sectors/diagnostics/modules/module_02/contracts.py](../../companies/audit/sectors/diagnostics/modules/module_02/contracts.py)
- [modules/module_02/coverage_diagnostics.py](../../modules/module_02/coverage_diagnostics.py) → [companies/audit/sectors/diagnostics/modules/module_02/coverage_diagnostics.py](../../companies/audit/sectors/diagnostics/modules/module_02/coverage_diagnostics.py)
- [modules/module_02/dual_validation.py](../../modules/module_02/dual_validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/dual_validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/dual_validation.py)
- [modules/module_02/environment.py](../../modules/module_02/environment.py) → [companies/audit/sectors/diagnostics/modules/module_02/environment.py](../../companies/audit/sectors/diagnostics/modules/module_02/environment.py)
- [modules/module_02/evidence.py](../../modules/module_02/evidence.py) → [companies/audit/sectors/diagnostics/modules/module_02/evidence.py](../../companies/audit/sectors/diagnostics/modules/module_02/evidence.py)
- [modules/module_02/evidence_workflow.py](../../modules/module_02/evidence_workflow.py) → [companies/audit/sectors/diagnostics/modules/module_02/evidence_workflow.py](../../companies/audit/sectors/diagnostics/modules/module_02/evidence_workflow.py)
- [modules/module_02/final_validation.py](../../modules/module_02/final_validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/final_validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/final_validation.py)
- [modules/module_02/homologation.py](../../modules/module_02/homologation.py) → [companies/audit/sectors/diagnostics/modules/module_02/homologation.py](../../companies/audit/sectors/diagnostics/modules/module_02/homologation.py)
- [modules/module_02/inventory.py](../../modules/module_02/inventory.py) → [companies/audit/sectors/diagnostics/modules/module_02/inventory.py](../../companies/audit/sectors/diagnostics/modules/module_02/inventory.py)
- [modules/module_02/module00_adapter.py](../../modules/module_02/module00_adapter.py) → [companies/audit/sectors/diagnostics/modules/module_02/module00_adapter.py](../../companies/audit/sectors/diagnostics/modules/module_02/module00_adapter.py)
- [modules/module_02/network.py](../../modules/module_02/network.py) → [companies/audit/sectors/diagnostics/modules/module_02/network.py](../../companies/audit/sectors/diagnostics/modules/module_02/network.py)
- [modules/module_02/pair_validation.py](../../modules/module_02/pair_validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/pair_validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/pair_validation.py)
- [modules/module_02/quickcheck.py](../../modules/module_02/quickcheck.py) → [companies/audit/sectors/diagnostics/modules/module_02/quickcheck.py](../../companies/audit/sectors/diagnostics/modules/module_02/quickcheck.py)
- [modules/module_02/release_validation.py](../../modules/module_02/release_validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/release_validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/release_validation.py)
- [modules/module_02/remote_signature.py](../../modules/module_02/remote_signature.py) → [companies/audit/sectors/diagnostics/modules/module_02/remote_signature.py](../../companies/audit/sectors/diagnostics/modules/module_02/remote_signature.py)
- [modules/module_02/security.py](../../modules/module_02/security.py) → [companies/audit/sectors/diagnostics/modules/module_02/security.py](../../companies/audit/sectors/diagnostics/modules/module_02/security.py)
- [modules/module_02/services_packages.py](../../modules/module_02/services_packages.py) → [companies/audit/sectors/diagnostics/modules/module_02/services_packages.py](../../companies/audit/sectors/diagnostics/modules/module_02/services_packages.py)
- [modules/module_02/signed_audit_context.py](../../modules/module_02/signed_audit_context.py) → [companies/audit/sectors/diagnostics/modules/module_02/signed_audit_context.py](../../companies/audit/sectors/diagnostics/modules/module_02/signed_audit_context.py)
- [modules/module_02/signed_homologation.py](../../modules/module_02/signed_homologation.py) → [companies/audit/sectors/diagnostics/modules/module_02/signed_homologation.py](../../companies/audit/sectors/diagnostics/modules/module_02/signed_homologation.py)
- [modules/module_02/snapshot.py](../../modules/module_02/snapshot.py) → [companies/audit/sectors/diagnostics/modules/module_02/snapshot.py](../../companies/audit/sectors/diagnostics/modules/module_02/snapshot.py)
- [modules/module_02/validation.py](../../modules/module_02/validation.py) → [companies/audit/sectors/diagnostics/modules/module_02/validation.py](../../companies/audit/sectors/diagnostics/modules/module_02/validation.py)

</details>

- [modules/module_02/adapters](../../modules/module_02/adapters) — Adaptar entradas e integrações do módulo. **audit**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_02/adapters/sg00_receipts.py](../../modules/module_02/adapters/sg00_receipts.py) → [companies/audit/sectors/diagnostics/modules/module_02/adapters/sg00_receipts.py](../../companies/audit/sectors/diagnostics/modules/module_02/adapters/sg00_receipts.py)
- [modules/module_02/adapters/sg00_signing.py](../../modules/module_02/adapters/sg00_signing.py) → [companies/audit/sectors/diagnostics/modules/module_02/adapters/sg00_signing.py](../../companies/audit/sectors/diagnostics/modules/module_02/adapters/sg00_signing.py)

</details>

- [modules/module_02/evidence](../../modules/module_02/evidence) — Produzir ou conservar evidência verificável. **audit**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_02/evidence/signature_verifier.py](../../modules/module_02/evidence/signature_verifier.py) → [companies/audit/sectors/diagnostics/modules/module_02/evidence/signature_verifier.py](../../companies/audit/sectors/diagnostics/modules/module_02/evidence/signature_verifier.py)
- [modules/module_02/evidence/signed_manifest.py](../../modules/module_02/evidence/signed_manifest.py) → [companies/audit/sectors/diagnostics/modules/module_02/evidence/signed_manifest.py](../../companies/audit/sectors/diagnostics/modules/module_02/evidence/signed_manifest.py)

</details>

- [modules/module_02/tests](../../modules/module_02/tests) — Verificar comportamento, isolamento, integração e recuperação. **audit**.

## module_03

- [modules/module_03](../../modules/module_03) — Hardening do sistema. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/__init__.py](../../modules/module_03/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/_package.py](../../companies/platform/sectors/hardening/modules/module_03/_package.py)
- [modules/module_03/__main__.py](../../modules/module_03/__main__.py) → [companies/platform/sectors/hardening/modules/module_03/__main__.py](../../companies/platform/sectors/hardening/modules/module_03/__main__.py)
- [modules/module_03/release_gate.py](../../modules/module_03/release_gate.py) → [companies/platform/sectors/hardening/modules/module_03/release_gate.py](../../companies/platform/sectors/hardening/modules/module_03/release_gate.py)

</details>

- [modules/module_03/adapters](../../modules/module_03/adapters) — Adaptar entradas e integrações do módulo. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/adapters/__init__.py](../../modules/module_03/adapters/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/adapters/_package.py](../../companies/platform/sectors/hardening/modules/module_03/adapters/_package.py)
- [modules/module_03/adapters/inventory.py](../../modules/module_03/adapters/inventory.py) → [companies/platform/sectors/hardening/modules/module_03/adapters/inventory.py](../../companies/platform/sectors/hardening/modules/module_03/adapters/inventory.py)

</details>

- [modules/module_03/block02](../../modules/module_03/block02) — Implementar o contrato do bloco 02. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/block02/__init__.py](../../modules/module_03/block02/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/block02/_package.py](../../companies/platform/sectors/hardening/modules/module_03/block02/_package.py)
- [modules/module_03/block02/contract.py](../../modules/module_03/block02/contract.py) → [companies/platform/sectors/hardening/modules/module_03/block02/contract.py](../../companies/platform/sectors/hardening/modules/module_03/block02/contract.py)

</details>

- [modules/module_03/detectors](../../modules/module_03/detectors) — Detectar o estado do controle. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/detectors/__init__.py](../../modules/module_03/detectors/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/detectors/_package.py](../../companies/platform/sectors/hardening/modules/module_03/detectors/_package.py)
- [modules/module_03/detectors/sysctl.py](../../modules/module_03/detectors/sysctl.py) → [companies/platform/sectors/hardening/modules/module_03/detectors/sysctl.py](../../companies/platform/sectors/hardening/modules/module_03/detectors/sysctl.py)

</details>

- [modules/module_03/evidence](../../modules/module_03/evidence) — Produzir ou conservar evidência verificável. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/evidence/__init__.py](../../modules/module_03/evidence/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/evidence/_package.py](../../companies/platform/sectors/hardening/modules/module_03/evidence/_package.py)
- [modules/module_03/evidence/serialize.py](../../modules/module_03/evidence/serialize.py) → [companies/platform/sectors/hardening/modules/module_03/evidence/serialize.py](../../companies/platform/sectors/hardening/modules/module_03/evidence/serialize.py)

</details>

- [modules/module_03/kernel_baseline](../../modules/module_03/kernel_baseline) — Conciliar o estado de referência do kernel. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/kernel_baseline/__init__.py](../../modules/module_03/kernel_baseline/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/kernel_baseline/_package.py](../../companies/platform/sectors/hardening/modules/module_03/kernel_baseline/_package.py)
- [modules/module_03/kernel_baseline/__main__.py](../../modules/module_03/kernel_baseline/__main__.py) → [companies/platform/sectors/hardening/modules/module_03/kernel_baseline/__main__.py](../../companies/platform/sectors/hardening/modules/module_03/kernel_baseline/__main__.py)
- [modules/module_03/kernel_baseline/reconcile.py](../../modules/module_03/kernel_baseline/reconcile.py) → [companies/platform/sectors/hardening/modules/module_03/kernel_baseline/reconcile.py](../../companies/platform/sectors/hardening/modules/module_03/kernel_baseline/reconcile.py)
- [modules/module_03/kernel_baseline/service.py](../../modules/module_03/kernel_baseline/service.py) → [companies/platform/sectors/hardening/modules/module_03/kernel_baseline/service.py](../../companies/platform/sectors/hardening/modules/module_03/kernel_baseline/service.py)

</details>

- [modules/module_03/planners](../../modules/module_03/planners) — Preparar planos para revisão. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/planners/__init__.py](../../modules/module_03/planners/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/planners/_package.py](../../companies/platform/sectors/hardening/modules/module_03/planners/_package.py)
- [modules/module_03/planners/plan.py](../../modules/module_03/planners/plan.py) → [companies/platform/sectors/hardening/modules/module_03/planners/plan.py](../../companies/platform/sectors/hardening/modules/module_03/planners/plan.py)

</details>

- [modules/module_03/policies](../../modules/module_03/policies) — Definir políticas aceitas. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/policies/__init__.py](../../modules/module_03/policies/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/policies/_package.py](../../companies/platform/sectors/hardening/modules/module_03/policies/_package.py)
- [modules/module_03/policies/catalog.py](../../modules/module_03/policies/catalog.py) → [companies/platform/sectors/hardening/modules/module_03/policies/catalog.py](../../companies/platform/sectors/hardening/modules/module_03/policies/catalog.py)

</details>

- [modules/module_03/privileged_read](../../modules/module_03/privileged_read) — Verificar leituras privilegiadas. **platform**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_03/privileged_read/__init__.py](../../modules/module_03/privileged_read/__init__.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/_package.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/_package.py)
- [modules/module_03/privileged_read/archive.py](../../modules/module_03/privileged_read/archive.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/archive.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/archive.py)
- [modules/module_03/privileged_read/assessment.py](../../modules/module_03/privileged_read/assessment.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/assessment.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/assessment.py)
- [modules/module_03/privileged_read/audit_cli.py](../../modules/module_03/privileged_read/audit_cli.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/audit_cli.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/audit_cli.py)
- [modules/module_03/privileged_read/audit_store_cli.py](../../modules/module_03/privileged_read/audit_store_cli.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/audit_store_cli.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/audit_store_cli.py)
- [modules/module_03/privileged_read/contract.py](../../modules/module_03/privileged_read/contract.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/contract.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/contract.py)
- [modules/module_03/privileged_read/verified.py](../../modules/module_03/privileged_read/verified.py) → [companies/platform/sectors/hardening/modules/module_03/privileged_read/verified.py](../../companies/platform/sectors/hardening/modules/module_03/privileged_read/verified.py)

</details>

- [modules/module_03/tests](../../modules/module_03/tests) — Verificar comportamento, isolamento, integração e recuperação. **platform**.

## module_07

- [modules/module_07](../../modules/module_07) — Evidências. **audit**.

<details><summary>Entradas de compatibilidade e implementações mantidas</summary>

- [modules/module_07/__init__.py](../../modules/module_07/__init__.py) → [companies/audit/sectors/evidence/modules/module_07/_package.py](../../companies/audit/sectors/evidence/modules/module_07/_package.py)
- [modules/module_07/__main__.py](../../modules/module_07/__main__.py) → [companies/audit/sectors/evidence/modules/module_07/__main__.py](../../companies/audit/sectors/evidence/modules/module_07/__main__.py)
- [modules/module_07/audit_quality.py](../../modules/module_07/audit_quality.py) → [companies/audit/sectors/evidence/modules/module_07/audit_quality.py](../../companies/audit/sectors/evidence/modules/module_07/audit_quality.py)
- [modules/module_07/baseline.py](../../modules/module_07/baseline.py) → [companies/audit/sectors/evidence/modules/module_07/baseline.py](../../companies/audit/sectors/evidence/modules/module_07/baseline.py)
- [modules/module_07/benchmark.py](../../modules/module_07/benchmark.py) → [companies/audit/sectors/evidence/modules/module_07/benchmark.py](../../companies/audit/sectors/evidence/modules/module_07/benchmark.py)
- [modules/module_07/evidence_verifier.py](../../modules/module_07/evidence_verifier.py) → [companies/audit/sectors/evidence/modules/module_07/evidence_verifier.py](../../companies/audit/sectors/evidence/modules/module_07/evidence_verifier.py)
- [modules/module_07/external_baseline.py](../../modules/module_07/external_baseline.py) → [companies/audit/sectors/evidence/modules/module_07/external_baseline.py](../../companies/audit/sectors/evidence/modules/module_07/external_baseline.py)
- [modules/module_07/history.py](../../modules/module_07/history.py) → [companies/audit/sectors/evidence/modules/module_07/history.py](../../companies/audit/sectors/evidence/modules/module_07/history.py)
- [modules/module_07/installation.py](../../modules/module_07/installation.py) → [companies/audit/sectors/evidence/modules/module_07/installation.py](../../companies/audit/sectors/evidence/modules/module_07/installation.py)
- [modules/module_07/lynis_parser.py](../../modules/module_07/lynis_parser.py) → [companies/audit/sectors/evidence/modules/module_07/lynis_parser.py](../../companies/audit/sectors/evidence/modules/module_07/lynis_parser.py)
- [modules/module_07/operator.py](../../modules/module_07/operator.py) → [companies/audit/sectors/evidence/modules/module_07/operator.py](../../companies/audit/sectors/evidence/modules/module_07/operator.py)
- [modules/module_07/review.py](../../modules/module_07/review.py) → [companies/audit/sectors/evidence/modules/module_07/review.py](../../companies/audit/sectors/evidence/modules/module_07/review.py)
- [modules/module_07/review_cli.py](../../modules/module_07/review_cli.py) → [companies/audit/sectors/evidence/modules/module_07/review_cli.py](../../companies/audit/sectors/evidence/modules/module_07/review_cli.py)
- [modules/module_07/semantic_audit.py](../../modules/module_07/semantic_audit.py) → [companies/audit/sectors/evidence/modules/module_07/semantic_audit.py](../../companies/audit/sectors/evidence/modules/module_07/semantic_audit.py)
- [modules/module_07/semantic_cli.py](../../modules/module_07/semantic_cli.py) → [companies/audit/sectors/evidence/modules/module_07/semantic_cli.py](../../companies/audit/sectors/evidence/modules/module_07/semantic_cli.py)

</details>

- [modules/module_07/docs](../../modules/module_07/docs) — Consultar guias, contratos operacionais e resultados dos ensaios. **audit**.
- [modules/module_07/tests](../../modules/module_07/tests) — Verificar comportamento, isolamento, integração e recuperação. **audit**.
- [modules/module_07/tests/fixtures](../../modules/module_07/tests/fixtures) — Fornecer dados controlados de teste. **audit**.

## module_08

- [modules/module_08](../../modules/module_08) — Licenciamento SG08. **commerce**.
- [modules/module_08/activation](../../modules/module_08/activation) — Ativar licenças. **commerce**.
- [modules/module_08/adapters](../../modules/module_08/adapters) — Adaptar entradas e integrações do módulo. **commerce**.
- [modules/module_08/contracts](../../modules/module_08/contracts) — Definir interfaces e contratos. **commerce**.
- [modules/module_08/crypto](../../modules/module_08/crypto) — Verificar assinaturas. **commerce**.
- [modules/module_08/distribution](../../modules/module_08/distribution) — Distribuir documentos de licença. **commerce**.
- [modules/module_08/docs](../../modules/module_08/docs) — Consultar guias, contratos operacionais e resultados dos ensaios. **commerce**.
- [modules/module_08/renewal](../../modules/module_08/renewal) — Renovar licenças. **commerce**.
- [modules/module_08/revocation](../../modules/module_08/revocation) — Revogar licenças. **commerce**.
- [modules/module_08/servers](../../modules/module_08/servers) — Representar servidores licenciados. **commerce**.
- [modules/module_08/tests](../../modules/module_08/tests) — Verificar comportamento, isolamento, integração e recuperação. **commerce**.
- [modules/module_08/validation](../../modules/module_08/validation) — Validar operações ou documentos. **commerce**.
