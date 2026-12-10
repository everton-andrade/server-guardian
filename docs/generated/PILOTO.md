# Piloto de contexto e explicação

Gerado por `python3 guardian-dev.py docs`. Não editar manualmente.

O código permanece legível; a economia vem de selecionar contexto. Nenhuma configuração de segurança é alterada por estes comandos.

## Uso

```bash
python3 guardian-dev.py contexto SG-03-KPTR
python3 guardian-dev.py contexto api-check --source
python3 guardian-dev.py impacto tools/application_probe.py
python3 guardian-dev.py explicar resultado.json
python3 guardian-dev.py medir
python3 guardian-dev.py docs --check
```

O modo compacto contém contratos, caminhos, símbolos e hashes. --source inclui o conteúdo atual de todos os arquivos selecionados. Leia dependências adicionais quando necessário; o catálogo não cobre todo o projeto.

Explicações usam estados reconhecidos e referências JSON Pointer. Não executam instruções do arquivo, não reproduzem campos de credenciais e não autenticam assinaturas. Para confiança criptográfica, use o verificador existente do Guardian.

## SG-03-KPTR

Restringir exposição de endereços do kernel com recuperação persistente.

Aplicação e recuperação exigem recibos existentes e verificação após reboot; impacto em aplicações exige verificações próprias.

Contrato atual:

```json
{
  "schema_version": 1,
  "control_id": "SG-03-KPTR",
  "module_id": "03",
  "description": "Restringir exposição de endereços do kernel",
  "resource": "sysctl.kernel.kptr_restrict",
  "privilege": "root_broker",
  "risk": "medium",
  "reversible": true,
  "requires_backup": true,
  "supported_distributions": [
    "ubuntu",
    "debian",
    "rocky"
  ],
  "version": "1.2.0",
  "family": "sysctl",
  "parameter": "kernel.kptr_restrict",
  "desired": 2,
  "scope": "persistent",
  "editions": [
    "free",
    "paid"
  ],
  "conditions": [
    "integer_parameter"
  ],
  "supported_versions": {
    "ubuntu": [
      "22.04",
      "24.04"
    ],
    "debian": [
      "13"
    ],
    "rocky": [
      "10.3"
    ]
  },
  "rationale": "Reduz a divulgação de endereços do kernel, inclusive em interfaces privilegiadas. Pode limitar depuração, profiling e ferramentas que dependem de símbolos do kernel; revisar essas aplicações antes de aprovar. Configuração persistente, com backup e recuperação pelo journal; a restauração após outro boot exige nova reinicialização e conferência."
}
```

| Arquivo | SHA-256 |
|---|---|
| controls/SG-03-KPTR.json | 5e79bb9d22472a24beb926d299805fdb439ab3101cf873443c882c1700d315a7 |
| tools/persistent_sysctl.py | d1a83033f0d373c16bb80f637d97df38b1365c04162a140bd8395322b324bab6 |
| tools/sysctl_selinux.py | 6f41f1fbee0d4936de10a11142dae9689d76c91c197cfaae18c55a5b8ad9cec7 |
| tools/sysctl_engine.py | 6c052c60cd11243f013bef3042820887e637217fadb5959eb8527b1b5a633aa9 |
| tools/control_broker.py | 38dcc7609417f7d7f2eac9176298ba56aa07d985880a7b8df11977cd8799806b |
| tools/control_plans.py | d83ab11df8621c20147344ba737ba7059e9a2d4ab8410200c717dfa4c331bd25 |
| tests/test_persistent_sysctl.py | 2bfbd198bb7725c66d28a1e9c920cdaa6f3085cb31e63c3f271b720697f92130 |
| tests/test_sysctl_selinux.py | 9bd68eb2ebecf07fa43b5b374424f5585f86698518ab651700f761447d9d1e98 |
| lab/persistence_acceptance.py | b58b1d26cfb2add0a6b42b9d20e94589dca03d980b96b6c391bdc1a591afe200 |
| lab/api_vm_acceptance.py | 46ac5367048bb419e03974e051c24ec7943b4b76fb613c5bd676eedf2b9245f7 |
| hardening/PERSISTENCIA.md | 734b408d9bccd6e2b2e58e71d2143b19618f697482172caa879b108cfe8f6806 |
| controls/CONTRIBUTING.md | d4b6be91a879384631d971dadd5a9be321fddf76d7e505726d078c8972bb42de |
| lab/reference_api/report.schema.json | 26e4dfae436244f6a57322fafe253457563b0c6df76fd85d950cd53a205131de |
| tools/application_probe.py | 312ec6d9506588ed143918eeba900ebcad7829b32ef84f1a75193b1f4e5ea9ae |
| tools/fleet_service.py | 3c303024b3f0d0b412b4f134ccd997339d2881655347155171705fd5785b021b |
| lab/reference_api/acceptance.py | 3e3ec59c4341e0b873b6fc2b0325b4b695a8f40502ad736c3894a5cff1485879 |
| tests/test_application_probe.py | 871698116a8ab0e06047567fae882d12032b4bee053d7dbe9806ab207a516a1a |
| lab/reference_api/tests/test_api.py | 146014b140edb5485d83105d4f9ddc6a4403005b8d82d4da48d41ef1471acb71 |
| lab/reference_api/README.md | 016ff2dede46cb4eaa625e20fce9df81f8718e0c001d2eca1db50b3e7085281b |
| lab/RESULTADOS-API.md | 0fdd411657b077adae8c08714986bd9ce299e8a4dc6ca6ab10898113b6f45c2c |

## api-check

Conferir conteúdo JSON da aplicação e registrar aceitação HTTP/SQL.

HTTP 200 isolado não prova integridade. Relatórios de aplicação não substituem recibos assinados do broker.

Contrato atual:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Server Guardian Reference API Acceptance v1",
  "type": "object",
  "required": [
    "schema_version",
    "generated_at",
    "boot_id",
    "environment",
    "database",
    "mode",
    "simulation",
    "status",
    "checks",
    "latency_ms",
    "latency_scope"
  ],
  "additionalProperties": false,
  "properties": {
    "schema_version": {
      "const": 1
    },
    "generated_at": {
      "type": "string",
      "format": "date-time"
    },
    "boot_id": {
      "type": "string",
      "format": "uuid"
    },
    "environment": {
      "type": "object",
      "required": [
        "os",
        "python",
        "contract"
      ],
      "properties": {
        "os": {
          "type": "string"
        },
        "python": {
          "type": "string"
        },
        "contract": {
          "const": "v1"
        }
      }
    },
    "database": {
      "type": "object"
    },
    "mode": {
      "enum": [
        "baseline",
        "verify"
      ]
    },
    "simulation": {
      "const": true
    },
    "status": {
      "enum": [
        "passed",
        "failed"
      ]
    },
    "checks": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": [
          "name",
          "status"
        ],
        "properties": {
          "name": {
            "type": "string"
          },
          "status": {
            "enum": [
              "passed",
              "failed",
              "inconclusive"
            ]
          },
          "duration_ms": {
            "type": "number",
            "minimum": 0
          },
          "error": {
            "type": "string"
          },
          "reason": {
            "type": "string"
          }
        }
      }
    },
    "latency_ms": {
      "type": "object",
      "required": [
        "samples",
        "median",
        "p95"
      ],
      "properties": {
        "samples": {
          "type": "integer",
          "minimum": 0
        },
        "median": {
          "type": [
            "number",
            "null"
          ]
        },
        "p95": {
          "type": [
            "number",
            "null"
          ]
        }
      }
    },
    "latency_scope": {
      "type": "string"
    }
  }
}
```

| Arquivo | SHA-256 |
|---|---|
| lab/reference_api/report.schema.json | 26e4dfae436244f6a57322fafe253457563b0c6df76fd85d950cd53a205131de |
| tools/application_probe.py | 312ec6d9506588ed143918eeba900ebcad7829b32ef84f1a75193b1f4e5ea9ae |
| tools/fleet_service.py | 3c303024b3f0d0b412b4f134ccd997339d2881655347155171705fd5785b021b |
| lab/reference_api/acceptance.py | 3e3ec59c4341e0b873b6fc2b0325b4b695a8f40502ad736c3894a5cff1485879 |
| tests/test_application_probe.py | 871698116a8ab0e06047567fae882d12032b4bee053d7dbe9806ab207a516a1a |
| lab/reference_api/tests/test_api.py | 146014b140edb5485d83105d4f9ddc6a4403005b8d82d4da48d41ef1471acb71 |
| lab/api_vm_acceptance.py | 46ac5367048bb419e03974e051c24ec7943b4b76fb613c5bd676eedf2b9245f7 |
| lab/reference_api/README.md | 016ff2dede46cb4eaa625e20fce9df81f8718e0c001d2eca1db50b3e7085281b |
| lab/RESULTADOS-API.md | 0fdd411657b077adae8c08714986bd9ce299e8a4dc6ca6ab10898113b6f45c2c |

## rocky-password

Planejar e testar uma política de senhas independente, com PAM/authselect nativos preservados.

Somente VM Rocky 10.3 com perfil local; teste nativo passwd/PAM, reboot e rollback. Não autoriza execução pelo broker.

Contrato atual:

```json
{
  "schema_version": 1,
  "id": "rocky",
  "target_versions": [
    "10.3"
  ],
  "status": "core_qualified_in_lab",
  "architecture": "x86_64",
  "cpu_baseline": "x86-64-v3",
  "python_minimum": "3.10",
  "native_python": "3.12",
  "package_manager": "dnf",
  "security_requirements": {
    "selinux": "Enforcing throughout acceptance; no global permissive mode",
    "crypto_policy": "preserve native DEFAULT; FIPS requires separate Ed25519 compatibility review",
    "firewall": "preserve native manager and rules"
  },
  "initial_scope": [
    "Controller and Agent installer",
    "signed audit",
    "five existing signed sysctl controls",
    "boot persistence and rollback"
  ],
  "not_enabled": [
    "Ubuntu/Debian PAM templates",
    "nftables lab firewall",
    "Ubuntu USG",
    "automatic DNS changes"
  ],
  "qualification": "Two disposable Rocky Linux 10.3 QEMU guests: five controls independently and combined, real boot persistence and recovery, faults, progressive groups, separate native Controller/Agent and synthetic API/PostgreSQL. Clean prepared checkpoints retain lab identities. Catalog v1.2.0 full-platform native receipts completed on 2026-11-27; not production/CIS certification",
  "evidence_date": "2026-11-25",
  "lab_qualifications": {
    "password_quality": {
      "status": "passed_native_lab",
      "profile": "local",
      "production_executor": false,
      "settings_source": "lab/rocky_password_trial.py:SETTINGS",
      "impact": "New password creation/changes including root; existing credentials preserved",
      "tested": "Native passwd/PAM as root and non-root on an ephemeral system account, refusal without credential mutation, adequate password acceptance, reboot, rollback across reboot, application preservation and cleanup with exact account database bytes",
      "not_qualified": [
        "SSSD/AD/custom profiles",
        "interactive login/SSH authentication",
        "faillock",
        "password expiration",
        "production privileged file-family integration"
      ]
    },
    "controller_agent": {
      "status": "passed_native_lab",
      "topology": "two_distinct_qemu_guests",
      "controller_private_key_generated_in_guest": true,
      "controller_rotation_qualified": false,
      "real_reboots": true,
      "signed_privileged_operations": true,
      "groups_and_rollback": true,
      "application": "Synthetic FastAPI/PostgreSQL; customer applications require their own checks"
    }
  },
  "qualification_report": "docs/RESULTADOS-ROCKY.md",
  "catalog_qualification_report": "docs/RESULTADOS-HOMOLOGACAO-1.2.0.md"
}
```

| Arquivo | SHA-256 |
|---|---|
| platforms/rocky-10.json | eb7ac158a8bd52871c8101a474fc2130dfdc172579a03c55fc835e7aa59c1386 |
| lab/rocky_password_trial.py | e84ac4baf1629802b7e2b76d1a286a77cef0f814904e3db36d6d540ba55aca8b |
| lab/rocky_password_acceptance.py | 7537a06d9bc47c4b0c4dcde43efd1952c3ebcbdfd53b7c5fbbe5a1ca5b4d9226 |
| lab/private_journal.py | 957673b4399432af9a94d3287ea438ca8078a8c3b6ac64454ab3b744b55e9fe0 |
| tools/sysctl_selinux.py | 6f41f1fbee0d4936de10a11142dae9689d76c91c197cfaae18c55a5b8ad9cec7 |
| tests/test_rocky_password_trial.py | d16a8f52c135e6b5d60541022c59a7ae32101c35afc6b590de65df42190105a6 |
| docs/ROCKY-SENHAS.md | b0af312b7e961b8f42f1328f176018f9291dc3c37fa7859e712e41f7089b1ee7 |
| docs/ROCKY.md | b107c54cc747cdf5825858c776db2b0f627beeca9e6cd5ad64d1368263d842d6 |

## saas-storage

saas-storage — organizações e contas locais isoladas

CLI Debian 13 userland validado em escopo próprio; não é SaaS online ou homologação física. Não modificar broker/Ed25519.

Contrato atual:

```json
{
  "schema_version": 1,
  "state_contract": "sg.saas.sqlite.v1",
  "interface": "sg.saas.cli.v1",
  "roles": [
    "platform_admin",
    "admin",
    "operator",
    "reader"
  ],
  "invariants": [
    "Organization scope comes from authenticated database principal",
    "No cross-organization access or self escalation",
    "Password hashing reuses existing Controller KDF",
    "Sessions revoked on role, password, active-state changes and local recovery",
    "OS state owner is trusted; training UI binds loopback; no qualified public network deployment",
    "Machine identities globally unique across organizations; single-use expiring invitation hashes",
    "Monitoring only reads; approved schedules run as trusted OS state owner without customer session",
    "No automatic retry of uncertain privileged application",
    "All control planning, signatures, receipts and recovery delegated to existing Workflow",
    "HTML and JSON exports are private static snapshots; no public network SaaS deployment",
    "Diagnostic maintenance windows do not configure or prove enforcement of system timers",
    "Listener policies require explicit administrator approval; unknown process/service coverage never proves conformity",
    "Local diagnosis never elevates privileges, installs updates or changes network access",
    "Fresh Agent SSH session is never proof of administrative or alternate console access",
    "SSH context diagnostics do not modify daemon configuration or authorize SSH changes",
    "Controller restore rehearsal never overwrites active state or claims recovery of external applications"
  ],
  "operations_contract": "sg.saas.operations.sqlite.v1",
  "diagnostic_policy_contract": "sg.machine-diagnostic-policy.v1",
  "training_contract": "sg.training.sqlite.v1"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |

## saas-auth

saas-auth — organizações e contas locais isoladas

CLI Debian 13 userland validado em escopo próprio; não é SaaS online ou homologação física. Não modificar broker/Ed25519.

Contrato atual:

```json
{
  "schema_version": 1,
  "state_contract": "sg.saas.sqlite.v1",
  "interface": "sg.saas.cli.v1",
  "roles": [
    "platform_admin",
    "admin",
    "operator",
    "reader"
  ],
  "invariants": [
    "Organization scope comes from authenticated database principal",
    "No cross-organization access or self escalation",
    "Password hashing reuses existing Controller KDF",
    "Sessions revoked on role, password, active-state changes and local recovery",
    "OS state owner is trusted; training UI binds loopback; no qualified public network deployment",
    "Machine identities globally unique across organizations; single-use expiring invitation hashes",
    "Monitoring only reads; approved schedules run as trusted OS state owner without customer session",
    "No automatic retry of uncertain privileged application",
    "All control planning, signatures, receipts and recovery delegated to existing Workflow",
    "HTML and JSON exports are private static snapshots; no public network SaaS deployment",
    "Diagnostic maintenance windows do not configure or prove enforcement of system timers",
    "Listener policies require explicit administrator approval; unknown process/service coverage never proves conformity",
    "Local diagnosis never elevates privileges, installs updates or changes network access",
    "Fresh Agent SSH session is never proof of administrative or alternate console access",
    "SSH context diagnostics do not modify daemon configuration or authorize SSH changes",
    "Controller restore rehearsal never overwrites active state or claims recovery of external applications"
  ],
  "operations_contract": "sg.saas.operations.sqlite.v1",
  "diagnostic_policy_contract": "sg.machine-diagnostic-policy.v1",
  "training_contract": "sg.training.sqlite.v1"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |

## saas-tenants

saas-tenants — organizações e contas locais isoladas

CLI Debian 13 userland validado em escopo próprio; não é SaaS online ou homologação física. Não modificar broker/Ed25519.

Contrato atual:

```json
{
  "schema_version": 1,
  "state_contract": "sg.saas.sqlite.v1",
  "interface": "sg.saas.cli.v1",
  "roles": [
    "platform_admin",
    "admin",
    "operator",
    "reader"
  ],
  "invariants": [
    "Organization scope comes from authenticated database principal",
    "No cross-organization access or self escalation",
    "Password hashing reuses existing Controller KDF",
    "Sessions revoked on role, password, active-state changes and local recovery",
    "OS state owner is trusted; training UI binds loopback; no qualified public network deployment",
    "Machine identities globally unique across organizations; single-use expiring invitation hashes",
    "Monitoring only reads; approved schedules run as trusted OS state owner without customer session",
    "No automatic retry of uncertain privileged application",
    "All control planning, signatures, receipts and recovery delegated to existing Workflow",
    "HTML and JSON exports are private static snapshots; no public network SaaS deployment",
    "Diagnostic maintenance windows do not configure or prove enforcement of system timers",
    "Listener policies require explicit administrator approval; unknown process/service coverage never proves conformity",
    "Local diagnosis never elevates privileges, installs updates or changes network access",
    "Fresh Agent SSH session is never proof of administrative or alternate console access",
    "SSH context diagnostics do not modify daemon configuration or authorize SSH changes",
    "Controller restore rehearsal never overwrites active state or claims recovery of external applications"
  ],
  "operations_contract": "sg.saas.operations.sqlite.v1",
  "diagnostic_policy_contract": "sg.machine-diagnostic-policy.v1",
  "training_contract": "sg.training.sqlite.v1"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| companies/platform/sectors/saas/tools/saas/service.py | b5bf20e15bf840765e2d3ece3ef8135a5889a602b4f66a33461c50dcb83c40e7 |
| tests/saas/test_tenants.py | d155316352204101ebb6b349c0db0ef41c26a11f4394b6df0704610474710dd0 |

## saas-cli

saas-cli — organizações e contas locais isoladas

CLI Debian 13 userland validado em escopo próprio; não é SaaS online ou homologação física. Não modificar broker/Ed25519.

Contrato atual:

```json
{
  "schema_version": 1,
  "state_contract": "sg.saas.sqlite.v1",
  "interface": "sg.saas.cli.v1",
  "roles": [
    "platform_admin",
    "admin",
    "operator",
    "reader"
  ],
  "invariants": [
    "Organization scope comes from authenticated database principal",
    "No cross-organization access or self escalation",
    "Password hashing reuses existing Controller KDF",
    "Sessions revoked on role, password, active-state changes and local recovery",
    "OS state owner is trusted; training UI binds loopback; no qualified public network deployment",
    "Machine identities globally unique across organizations; single-use expiring invitation hashes",
    "Monitoring only reads; approved schedules run as trusted OS state owner without customer session",
    "No automatic retry of uncertain privileged application",
    "All control planning, signatures, receipts and recovery delegated to existing Workflow",
    "HTML and JSON exports are private static snapshots; no public network SaaS deployment",
    "Diagnostic maintenance windows do not configure or prove enforcement of system timers",
    "Listener policies require explicit administrator approval; unknown process/service coverage never proves conformity",
    "Local diagnosis never elevates privileges, installs updates or changes network access",
    "Fresh Agent SSH session is never proof of administrative or alternate console access",
    "SSH context diagnostics do not modify daemon configuration or authorize SSH changes",
    "Controller restore rehearsal never overwrites active state or claims recovery of external applications"
  ],
  "operations_contract": "sg.saas.operations.sqlite.v1",
  "diagnostic_policy_contract": "sg.machine-diagnostic-policy.v1",
  "training_contract": "sg.training.sqlite.v1"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| guardian-saas.py | 827f9f4d2c634b63502883fb20c8e5a54b84bc0bf97c2f29fd034b9254366ae0 |
| companies/platform/sectors/saas/tools/saas/cli.py | 50ceb68c9da03a384e9a9192f84f0cd6a83a3ac9ad924065ece6db1d08a009fe |
| companies/platform/sectors/saas/tools/saas/_package.py | 894dffacc058c996c74e8faed495b2b57bf5fbefbfc20489a1b60ff4d3099aeb |
| companies/platform/sectors/saas/tools/saas/cli_operations.py | 34925a2ba7e1973bb4b5178d2919c83d0bf8be121b9937d8046296caf4b47d91 |
| tests/saas/test_cli.py | f017cca90562bc2cde481a8e3dc38881eed77648c6eefec7c36d5c99f820119f |
| lab/saas_cli_acceptance.py | 036cd9453e15eb16fcee46f9ff0bea99db85f437f427f8a1a57cede82586f5ec |
| companies/platform/sectors/saas/tools/saas/machines.py | cb2fe8a7a4d75f8121b4faa8d57ae2720f9c8d2ab59247ec8fdd737a95ff6073 |
| companies/platform/sectors/saas/tools/saas/remote_adapter.py | e819cff4e4ef99509d495f34510953705815e0063763f000ea487d31cf281d6e |
| companies/platform/sectors/saas/tools/saas/rollouts.py | 60ff4a049c3c3c3edb8e7c9dc6531462827427e2e4ea7aa9c0a79af6b3162220 |
| companies/platform/sectors/saas/tools/saas/reports.py | ad590adadd236ba9eeb4d78b3b01626d1d80e0fe73dd963b3d0bf664787256bb |
| companies/platform/sectors/saas/tools/saas/monitor.py | b2f6a3fa7e5f3354742a874e73a48263d5d689ab5ee06cfff11d15d8f20c7cda |
| sg-module00-controller-agent-v0.1/sg00/maintenance.py | aa583880f70ce2e06f24ad299a9f1796d84af8125b10befcb37ceb80f12d2943 |
| companies/platform/sectors/saas/tools/saas/diagnostic_policy.py | 57e096ae5c8ebcd145aa5b127b5554989fee7f294cb5e747e174620bda89042f |
| companies/platform/sectors/saas/tools/saas/diagnostic_view.py | 1b051f17cbf5e65805bf408af7aaf38a2f86e6737fa4c3f59a9b4eb6f27f29f5 |
| companies/platform/sectors/saas/tools/saas/local_diagnostics.py | 3b8fa93e74809ca0a9c96fc50f12ce27e9dc9cff15a157e7f33c25d415cd0f82 |
| guardian-diagnostics.py | 5fc5da0ae1a449af4988c637dcb738d0269cd0f22def0b89a2bcd5420e23c2d4 |
| sg-module00-controller-agent-v0.1/sg00/diagnostic_queries.py | f39c22d78cdcd86cec49a3e3ff7b8f03c2478bec2b18ed1d71fbc09000322bdb |
| sg-module00-controller-agent-v0.1/sg00/update_diagnostics.py | 3961a2fac4e1f8fdb135caec98a4932e0c0dec48692c575c44cc7b0640aaf8da |
| sg-module00-controller-agent-v0.1/sg00/listener_diagnostics.py | d044f6a79781835cf284f9e057d21449415b7f79fb5ef821b3bb1304f96a3909 |
| sg-module00-controller-agent-v0.1/sg00/access_diagnostics.py | 06f32c2312be9c0bf9e7df0ac502b0919b70e481dd59fa5e27e405b5f8d17561 |
| sg-module00-controller-agent-v0.1/sg00/integrity_diagnostics.py | c2c5c70af770640f882792611f529c80807c0095598436bb4507df89dde91768 |
| companies/platform/sectors/saas/tools/saas/access_review.py | 00a0635e2426379153a0b7e72b1c0e0084cfabbeda745256839df49b3427fe75 |
| companies/platform/sectors/saas/tools/saas/access_checks.py | b95f7763836735b3e9357072b6e9e798c6d2d2f75b9219f2c5938f4ec57dcc77 |
| companies/platform/sectors/saas/tools/saas/recovery_check.py | 0570379dea1aa72cf39014af75dd4ab6991716fb6fd86b60485ff1b821c11fa0 |
| tests/saas/test_operations.py | d30a98c833595a0d5a5a04e2ccde8c5e3669abaca7b7330d0c396fb191af2f9a |
| lab/saas_operations_acceptance.py | 95921d8834834c3795f857c26e209f27c8eeb8f5552034f06cbb259705b36557 |
| tests/test_group_rollback.py | d9c2a4f010d748003680fc86fc46a4bfa71218dd702836cebba3c78128aca7a5 |
| tests/test_control_plans.py | abc404f67a3301478be0a7a40a15b54eb240f799e46316a889b7fedba811d40c |
| tests/test_persistent_sysctl.py | 2bfbd198bb7725c66d28a1e9c920cdaa6f3085cb31e63c3f271b720697f92130 |
| tests/saas/test_diagnostics.py | 043bc78b99a36d3233f84d6626901c7c791c8910ccee8b0fcb72fa360b6b6b94 |
| tests/saas/test_access_integrity.py | 5b7d5f169b76183373871c7a11f719bbb2a31a1f343d25bb261838e9e9344ebe |
| docs/saas/OPERACOES.md | 6fb39074e576e01c579e43134689034769f0f5d534fa9415cdc08f3d9aeb6cb5 |
| docs/saas/DIAGNOSTICO.md | bd009cd3fc2e6a556df4f4c6600d0f7353114d99bca1fe89a73c754bb4e19c91 |
| docs/saas/ACESSO-INTEGRIDADE.md | 495b17beb2d433d4f4a29ec9b73d6fe5eb501afc23299882171dc27f1611c45a |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| companies/platform/sectors/saas/tools/saas/service.py | b5bf20e15bf840765e2d3ece3ef8135a5889a602b4f66a33461c50dcb83c40e7 |
| tests/saas/test_tenants.py | d155316352204101ebb6b349c0db0ef41c26a11f4394b6df0704610474710dd0 |
| intelligence/training-contract.json | fe4ea9708eecacb3438984fa2bcda6cfe74db02f83e46737cb8914c5ea8d4ff0 |
| companies/platform/sectors/people/tools/saas/training/_package.py | 40b72e33d912a5bb4f678b885dc02e2eb7de0dff2500beb0e535e8854c9e9ac8 |
| companies/platform/sectors/people/tools/saas/training/schema.py | 600e1f5a100bb6bda95793122b74661a8cc2d4f96da7c03e986b655d8ac63ad0 |
| companies/platform/sectors/people/tools/saas/training/validation.py | f1a207a3ff45770ca7bfdd5fa980d89c839864875ce41664ed7462288b9fdfa9 |
| companies/platform/sectors/people/tools/saas/training/service.py | dcc0b555e788b21f1836b4db0e8232dfe3ac475c72a76382def1f59116947d9f |
| companies/platform/sectors/people/tools/saas/training/mail.py | c07b937c1683192f802ad936100c81369fb3e29e4e2d910ac6f4c95342d6e300 |
| companies/platform/sectors/people/tools/saas/training/worker.py | 0a69fb1ae52b9cc0ba9f2fafb1f9d3dd988f66ce5b160b67dbf63bc1837bb353 |
| companies/platform/sectors/people/tools/saas/training/exercises.py | 2db3dc4d74718aa016b156330494aedbec2e9c9700a4526c3272bfeb5955f3ef |
| companies/platform/sectors/people/tools/saas/training/reports.py | 253a4aa598dd3963d2e18580f7770a39438870325ae6fdcf3d2cbe28f202827b |
| companies/platform/sectors/people/tools/saas/training/comparison.py | 11905cbf97131f46a5af11a960ce989d2d97a3b4c94db10a95159bc2a02e3366 |
| companies/platform/sectors/people/tools/saas/training/privacy.py | a6846e6c706c9aab292aa719851c8e21244ef1c6fc252a5d3f32b16d17e08c17 |
| companies/platform/sectors/people/tools/saas/training/cli.py | 36cd66a4753ad41ae23494ac6d389adcbb7ad4a781cf8ead7dc25fcf65a7e4e0 |
| tests/saas/training/test_training.py | 0c7d241c583804b8ad3d42849fff264323dd19a1f930da6b97607e5931d68c43 |
| tests/saas/training/test_smtp.py | fb25cd2567ebb75cfbd1e1501da98288197cf93426de6fc473a57fe2fc07338b |
| lab/training_cli_acceptance.py | bd158aeaf15fe36ddfaff17a187d26b87f11913fa6e98702dfadc5587659d860 |
| lab/training_update_acceptance.py | affa1a3f2f4c14e7fbbb02adf56e62eea927ec0ce48cd95b52fd9bb961b7787b |
| docs/saas/TREINAMENTO.md | 0333df55ad0abeabed709cb69e47556808b19cb058fa1af868a9fd9c3d08be5f |

## dev-tools

Contexto, testes resumidos, estado e medições de manutenção

Saída resumida não substitui logs, testes completos ou homologação; medir artefatos não mede cobrança da conversa.

Contrato atual:

```json
{
  "schema_version": 1,
  "unknown_impact": "full_suite",
  "mandatory_guards": [
    "signed_policy",
    "execution_receipts",
    "receipt_isolation"
  ],
  "test_cache": false,
  "state_freshness": "code fingerprint and verified log/JUnit hashes",
  "metrics": "artifact bytes and optional o200k_base tokens; no API billing claims"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/dev-contract.json | 5da841823e6cf447f825a6be60c3c0e4770d3d424a1e77cfa511bce6bd17a7eb |
| guardian-dev.py | 265bfd7d3e1f5f1e4d72cfe577abfd86935cf77d17a37d642cb961edef5dcceb |
| guardian-test.py | d15d86a70266bfeaf1798e75870734cf62db03352ab046c3a52ce2aa8081ea9b |
| companies/platform/sectors/control_plane/tools/project_intelligence.py | fe30c1ca681abce6385485cfb732721ac0ceca99647d47e6916f49dac44c1cf0 |
| tools/test_runner.py | f3b7fafdf4a262375bc22ee6062d4d423d3d24eb2662c804ab9bbb17382eaa76 |
| companies/platform/sectors/control_plane/tools/saas_checks.py | ce6acc3b7c37f45392f203660cda9cd8ef31caf11c790ec8ae2e16df2c819b14 |
| companies/platform/sectors/control_plane/tools/dev_state.py | 1189522a75845e35a5db13eba972ee1d974e78de2d275d936a6c0c062278431e |
| companies/platform/sectors/control_plane/tools/context_metrics.py | e9a8eed6f6936c55b21b268dddc655768cdb3c1da6cc62baf9c3ff539c317f97 |
| tests/test_dev_optimization.py | 32a4bb03f97b9c63ae7c3db3490711bac523e3ddb4870a5ade64861a8d85d6ca |
| tests/test_test_runner.py | ddc10ff2860db6111b86e85fa44432810d8c181a7eb7ffa3202726a175be329c |
| tests/test_project_intelligence.py | 19ca2460a77c2d0e4e843f9bf8b2f5ef712df1b1de1a7b1e94a2848312bd74fc |
| docs/OTIMIZACAO-CONTEXTO.md | c29bdb23855ccf74e22c5711a17f1ef2e7f5808b0356f4f2145508f6356ac43f |

## saas-operations

Cadastro, saúde da frota, drift, manutenção, planos por grupos, relatórios e recuperação delegada

CLI e HTML estático. Coleta usa SSH/Ed25519 existente; aplicação e recuperação delegadas ao Workflow. Fixtures não equivalem a reboot ou broker root real.

Contrato atual:

```json
{
  "schema_version": 1,
  "state_contract": "sg.saas.sqlite.v1",
  "interface": "sg.saas.cli.v1",
  "roles": [
    "platform_admin",
    "admin",
    "operator",
    "reader"
  ],
  "invariants": [
    "Organization scope comes from authenticated database principal",
    "No cross-organization access or self escalation",
    "Password hashing reuses existing Controller KDF",
    "Sessions revoked on role, password, active-state changes and local recovery",
    "OS state owner is trusted; training UI binds loopback; no qualified public network deployment",
    "Machine identities globally unique across organizations; single-use expiring invitation hashes",
    "Monitoring only reads; approved schedules run as trusted OS state owner without customer session",
    "No automatic retry of uncertain privileged application",
    "All control planning, signatures, receipts and recovery delegated to existing Workflow",
    "HTML and JSON exports are private static snapshots; no public network SaaS deployment",
    "Diagnostic maintenance windows do not configure or prove enforcement of system timers",
    "Listener policies require explicit administrator approval; unknown process/service coverage never proves conformity",
    "Local diagnosis never elevates privileges, installs updates or changes network access",
    "Fresh Agent SSH session is never proof of administrative or alternate console access",
    "SSH context diagnostics do not modify daemon configuration or authorize SSH changes",
    "Controller restore rehearsal never overwrites active state or claims recovery of external applications"
  ],
  "operations_contract": "sg.saas.operations.sqlite.v1",
  "diagnostic_policy_contract": "sg.machine-diagnostic-policy.v1",
  "training_contract": "sg.training.sqlite.v1"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| companies/platform/sectors/saas/tools/saas/machines.py | cb2fe8a7a4d75f8121b4faa8d57ae2720f9c8d2ab59247ec8fdd737a95ff6073 |
| companies/platform/sectors/saas/tools/saas/remote_adapter.py | e819cff4e4ef99509d495f34510953705815e0063763f000ea487d31cf281d6e |
| companies/platform/sectors/saas/tools/saas/rollouts.py | 60ff4a049c3c3c3edb8e7c9dc6531462827427e2e4ea7aa9c0a79af6b3162220 |
| companies/platform/sectors/saas/tools/saas/reports.py | ad590adadd236ba9eeb4d78b3b01626d1d80e0fe73dd963b3d0bf664787256bb |
| companies/platform/sectors/saas/tools/saas/monitor.py | b2f6a3fa7e5f3354742a874e73a48263d5d689ab5ee06cfff11d15d8f20c7cda |
| sg-module00-controller-agent-v0.1/sg00/maintenance.py | aa583880f70ce2e06f24ad299a9f1796d84af8125b10befcb37ceb80f12d2943 |
| companies/platform/sectors/saas/tools/saas/diagnostic_policy.py | 57e096ae5c8ebcd145aa5b127b5554989fee7f294cb5e747e174620bda89042f |
| companies/platform/sectors/saas/tools/saas/diagnostic_view.py | 1b051f17cbf5e65805bf408af7aaf38a2f86e6737fa4c3f59a9b4eb6f27f29f5 |
| companies/platform/sectors/saas/tools/saas/local_diagnostics.py | 3b8fa93e74809ca0a9c96fc50f12ce27e9dc9cff15a157e7f33c25d415cd0f82 |
| guardian-diagnostics.py | 5fc5da0ae1a449af4988c637dcb738d0269cd0f22def0b89a2bcd5420e23c2d4 |
| sg-module00-controller-agent-v0.1/sg00/diagnostic_queries.py | f39c22d78cdcd86cec49a3e3ff7b8f03c2478bec2b18ed1d71fbc09000322bdb |
| sg-module00-controller-agent-v0.1/sg00/update_diagnostics.py | 3961a2fac4e1f8fdb135caec98a4932e0c0dec48692c575c44cc7b0640aaf8da |
| sg-module00-controller-agent-v0.1/sg00/listener_diagnostics.py | d044f6a79781835cf284f9e057d21449415b7f79fb5ef821b3bb1304f96a3909 |
| sg-module00-controller-agent-v0.1/sg00/access_diagnostics.py | 06f32c2312be9c0bf9e7df0ac502b0919b70e481dd59fa5e27e405b5f8d17561 |
| sg-module00-controller-agent-v0.1/sg00/integrity_diagnostics.py | c2c5c70af770640f882792611f529c80807c0095598436bb4507df89dde91768 |
| companies/platform/sectors/saas/tools/saas/access_review.py | 00a0635e2426379153a0b7e72b1c0e0084cfabbeda745256839df49b3427fe75 |
| companies/platform/sectors/saas/tools/saas/access_checks.py | b95f7763836735b3e9357072b6e9e798c6d2d2f75b9219f2c5938f4ec57dcc77 |
| companies/platform/sectors/saas/tools/saas/recovery_check.py | 0570379dea1aa72cf39014af75dd4ab6991716fb6fd86b60485ff1b821c11fa0 |
| tests/saas/test_operations.py | d30a98c833595a0d5a5a04e2ccde8c5e3669abaca7b7330d0c396fb191af2f9a |
| lab/saas_operations_acceptance.py | 95921d8834834c3795f857c26e209f27c8eeb8f5552034f06cbb259705b36557 |
| tests/test_group_rollback.py | d9c2a4f010d748003680fc86fc46a4bfa71218dd702836cebba3c78128aca7a5 |
| tests/test_control_plans.py | abc404f67a3301478be0a7a40a15b54eb240f799e46316a889b7fedba811d40c |
| tests/test_persistent_sysctl.py | 2bfbd198bb7725c66d28a1e9c920cdaa6f3085cb31e63c3f271b720697f92130 |
| tests/saas/test_diagnostics.py | 043bc78b99a36d3233f84d6626901c7c791c8910ccee8b0fcb72fa360b6b6b94 |
| tests/saas/test_access_integrity.py | 5b7d5f169b76183373871c7a11f719bbb2a31a1f343d25bb261838e9e9344ebe |
| docs/saas/OPERACOES.md | 6fb39074e576e01c579e43134689034769f0f5d534fa9415cdc08f3d9aeb6cb5 |
| docs/saas/DIAGNOSTICO.md | bd009cd3fc2e6a556df4f4c6600d0f7353114d99bca1fe89a73c754bb4e19c91 |
| docs/saas/ACESSO-INTEGRIDADE.md | 495b17beb2d433d4f4a29ec9b73d6fe5eb501afc23299882171dc27f1611c45a |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| companies/platform/sectors/saas/tools/saas/service.py | b5bf20e15bf840765e2d3ece3ef8135a5889a602b4f66a33461c50dcb83c40e7 |
| tests/saas/test_tenants.py | d155316352204101ebb6b349c0db0ef41c26a11f4394b6df0704610474710dd0 |

## saas-training

Campanhas educativas aprovadas, fila persistente, relatos, reforço, métricas e recuperação isolada

CLI local, captura privada e fixture SMTP STARTTLS; resultado incerto não é reenviado. Não comprova entrega real, piloto público ou homologação nativa dev7.

Contrato atual:

```json
{
  "schema_version": 1,
  "storage": "sg.training.sqlite.v1",
  "report": "sg.training.report.v1",
  "comparison": "sg.training.comparison.v1",
  "interface": "existing sg.saas.cli.v1 plus local web forms",
  "invariants": [
    "Existing SaaS authentication, account hashing and organization authorization are reused",
    "No Agent installation, broker operations or credential collection for exercises",
    "Admin approves the exact audience, schedule, frozen template and delivery mode",
    "Default capture accepts reserved .test/.invalid recipients and never sends externally",
    "SMTP requires a private explicitly enabled allowlist configuration and verified TLS certificates; domain/authorization references are declarations, not automatic verification",
    "Accepted SMTP submission is never reported as confirmed inbox delivery",
    "Uncertain submissions are not retried; local interrupted capture is idempotent",
    "GET visits are unclassified and never automatically attributed as human failures",
    "Public actions require expiring per-message capabilities and single-use form nonces; link possession is not person authentication",
    "Local UI is loopback-only; a configured HTTPS proxy origin serves only its own tenant exercise routes, never admin routes",
    "Aggregate reports omit participant addresses and capability tokens; individual reports and local capture viewer require admin role",
    "Retention/forget remove active records and local payloads, not forensic traces or external backups",
    "Recovery rehearsal copies SQLite/workspaces/local mail in isolation and never replays deliveries",
    "Public deployment, real delivery, provider webhooks and native OS dev7 qualification remain separate evidence gates"
  ],
  "limits": {
    "people_per_organization": 1000,
    "campaigns_per_organization": 200,
    "people_per_campaign": 500,
    "jobs_per_organization": 10000,
    "runs": 12,
    "accepted_per_organization_day": 100,
    "minimum_person_interval_days": 7,
    "retention_days": 90
  }
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| companies/platform/sectors/saas/tools/saas/service.py | b5bf20e15bf840765e2d3ece3ef8135a5889a602b4f66a33461c50dcb83c40e7 |
| tests/saas/test_tenants.py | d155316352204101ebb6b349c0db0ef41c26a11f4394b6df0704610474710dd0 |
| intelligence/training-contract.json | fe4ea9708eecacb3438984fa2bcda6cfe74db02f83e46737cb8914c5ea8d4ff0 |
| companies/platform/sectors/people/tools/saas/training/_package.py | 40b72e33d912a5bb4f678b885dc02e2eb7de0dff2500beb0e535e8854c9e9ac8 |
| companies/platform/sectors/people/tools/saas/training/schema.py | 600e1f5a100bb6bda95793122b74661a8cc2d4f96da7c03e986b655d8ac63ad0 |
| companies/platform/sectors/people/tools/saas/training/validation.py | f1a207a3ff45770ca7bfdd5fa980d89c839864875ce41664ed7462288b9fdfa9 |
| companies/platform/sectors/people/tools/saas/training/service.py | dcc0b555e788b21f1836b4db0e8232dfe3ac475c72a76382def1f59116947d9f |
| companies/platform/sectors/people/tools/saas/training/mail.py | c07b937c1683192f802ad936100c81369fb3e29e4e2d910ac6f4c95342d6e300 |
| companies/platform/sectors/people/tools/saas/training/worker.py | 0a69fb1ae52b9cc0ba9f2fafb1f9d3dd988f66ce5b160b67dbf63bc1837bb353 |
| companies/platform/sectors/people/tools/saas/training/exercises.py | 2db3dc4d74718aa016b156330494aedbec2e9c9700a4526c3272bfeb5955f3ef |
| companies/platform/sectors/people/tools/saas/training/reports.py | 253a4aa598dd3963d2e18580f7770a39438870325ae6fdcf3d2cbe28f202827b |
| companies/platform/sectors/people/tools/saas/training/comparison.py | 11905cbf97131f46a5af11a960ce989d2d97a3b4c94db10a95159bc2a02e3366 |
| companies/platform/sectors/people/tools/saas/training/privacy.py | a6846e6c706c9aab292aa719851c8e21244ef1c6fc252a5d3f32b16d17e08c17 |
| companies/platform/sectors/people/tools/saas/training/cli.py | 36cd66a4753ad41ae23494ac6d389adcbb7ad4a781cf8ead7dc25fcf65a7e4e0 |
| tests/saas/training/test_training.py | 0c7d241c583804b8ad3d42849fff264323dd19a1f930da6b97607e5931d68c43 |
| tests/saas/training/test_smtp.py | fb25cd2567ebb75cfbd1e1501da98288197cf93426de6fc473a57fe2fc07338b |
| lab/training_cli_acceptance.py | bd158aeaf15fe36ddfaff17a187d26b87f11913fa6e98702dfadc5587659d860 |
| lab/training_update_acceptance.py | affa1a3f2f4c14e7fbbb02adf56e62eea927ec0ce48cd95b52fd9bb961b7787b |
| docs/saas/TREINAMENTO.md | 0333df55ad0abeabed709cb69e47556808b19cb058fa1af868a9fd9c3d08be5f |

## saas-training-web

Portal de treinamento local, caixa de teste e formulários de participantes

HTTP e navegador headless em dados sintéticos. Origem pública de proxy é testada como contrato local; TLS externo e serviço SaaS público não implantados.

Contrato atual:

```json
{
  "schema_version": 1,
  "storage": "sg.training.sqlite.v1",
  "report": "sg.training.report.v1",
  "comparison": "sg.training.comparison.v1",
  "interface": "existing sg.saas.cli.v1 plus local web forms",
  "invariants": [
    "Existing SaaS authentication, account hashing and organization authorization are reused",
    "No Agent installation, broker operations or credential collection for exercises",
    "Admin approves the exact audience, schedule, frozen template and delivery mode",
    "Default capture accepts reserved .test/.invalid recipients and never sends externally",
    "SMTP requires a private explicitly enabled allowlist configuration and verified TLS certificates; domain/authorization references are declarations, not automatic verification",
    "Accepted SMTP submission is never reported as confirmed inbox delivery",
    "Uncertain submissions are not retried; local interrupted capture is idempotent",
    "GET visits are unclassified and never automatically attributed as human failures",
    "Public actions require expiring per-message capabilities and single-use form nonces; link possession is not person authentication",
    "Local UI is loopback-only; a configured HTTPS proxy origin serves only its own tenant exercise routes, never admin routes",
    "Aggregate reports omit participant addresses and capability tokens; individual reports and local capture viewer require admin role",
    "Retention/forget remove active records and local payloads, not forensic traces or external backups",
    "Recovery rehearsal copies SQLite/workspaces/local mail in isolation and never replays deliveries",
    "Public deployment, real delivery, provider webhooks and native OS dev7 qualification remain separate evidence gates"
  ],
  "limits": {
    "people_per_organization": 1000,
    "campaigns_per_organization": 200,
    "people_per_campaign": 500,
    "jobs_per_organization": 10000,
    "runs": 12,
    "accepted_per_organization_day": 100,
    "minimum_person_interval_days": 7,
    "retention_days": 90
  }
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/saas-contract.json | ddf10211ebee5c6ba8faf333441ee4ec3c4e0224d2ba58fca39403727f5ca877 |
| companies/platform/sectors/saas/tools/saas/authentication.py | 479e82d8503047fef6c2859297fdc9011c9aa12a58223aca27842467586e9181 |
| companies/platform/sectors/control_plane/tools/controller_auth.py | 4b3ea76c05067686c473b6868278250585177e346ee4f03ef9eff68a6dba0eac |
| tests/saas/test_authentication.py | ca2f7b832ae5b42bc2511407e528c0fe50257bccef653986cdbac2324b80416c |
| tests/test_controller_auth.py | 2c5d86c9677dad55783d8e66a6a77260109d9d83f67e9b1db82dbf93466a97d3 |
| docs/saas/CLI.md | ab51a489d671acf28c80bcc1581ee4d4d2167a4c6e1e224f9d13f1d86af44d11 |
| companies/platform/sectors/saas/tools/saas/storage.py | 2b13cb82951cade102f1b5fd334ceaf6e7a0215c0e78455a782848b245c72961 |
| companies/platform/sectors/saas/tools/saas/models.py | 9d43f87cf0a784174f28ae8f3f5cae054131c4a1f7cda20320166c1ae49aee50 |
| companies/platform/sectors/saas/tools/saas/operations_schema.py | a1fa209f5273c64d2216d5baf294be886701c406ba8a9188182401d97bff6fdd |
| tests/saas/test_persistence.py | 74d362d066d0bf4232696188bbc71cfef9abc126f68450db031be495a983bd5a |
| companies/platform/sectors/saas/tools/saas/service.py | b5bf20e15bf840765e2d3ece3ef8135a5889a602b4f66a33461c50dcb83c40e7 |
| tests/saas/test_tenants.py | d155316352204101ebb6b349c0db0ef41c26a11f4394b6df0704610474710dd0 |
| intelligence/training-contract.json | fe4ea9708eecacb3438984fa2bcda6cfe74db02f83e46737cb8914c5ea8d4ff0 |
| companies/platform/sectors/people/tools/saas/training/_package.py | 40b72e33d912a5bb4f678b885dc02e2eb7de0dff2500beb0e535e8854c9e9ac8 |
| companies/platform/sectors/people/tools/saas/training/schema.py | 600e1f5a100bb6bda95793122b74661a8cc2d4f96da7c03e986b655d8ac63ad0 |
| companies/platform/sectors/people/tools/saas/training/validation.py | f1a207a3ff45770ca7bfdd5fa980d89c839864875ce41664ed7462288b9fdfa9 |
| companies/platform/sectors/people/tools/saas/training/service.py | dcc0b555e788b21f1836b4db0e8232dfe3ac475c72a76382def1f59116947d9f |
| companies/platform/sectors/people/tools/saas/training/mail.py | c07b937c1683192f802ad936100c81369fb3e29e4e2d910ac6f4c95342d6e300 |
| companies/platform/sectors/people/tools/saas/training/worker.py | 0a69fb1ae52b9cc0ba9f2fafb1f9d3dd988f66ce5b160b67dbf63bc1837bb353 |
| companies/platform/sectors/people/tools/saas/training/exercises.py | 2db3dc4d74718aa016b156330494aedbec2e9c9700a4526c3272bfeb5955f3ef |
| companies/platform/sectors/people/tools/saas/training/reports.py | 253a4aa598dd3963d2e18580f7770a39438870325ae6fdcf3d2cbe28f202827b |
| companies/platform/sectors/people/tools/saas/training/comparison.py | 11905cbf97131f46a5af11a960ce989d2d97a3b4c94db10a95159bc2a02e3366 |
| companies/platform/sectors/people/tools/saas/training/privacy.py | a6846e6c706c9aab292aa719851c8e21244ef1c6fc252a5d3f32b16d17e08c17 |
| companies/platform/sectors/people/tools/saas/training/cli.py | 36cd66a4753ad41ae23494ac6d389adcbb7ad4a781cf8ead7dc25fcf65a7e4e0 |
| tests/saas/training/test_training.py | 0c7d241c583804b8ad3d42849fff264323dd19a1f930da6b97607e5931d68c43 |
| tests/saas/training/test_smtp.py | fb25cd2567ebb75cfbd1e1501da98288197cf93426de6fc473a57fe2fc07338b |
| lab/training_cli_acceptance.py | bd158aeaf15fe36ddfaff17a187d26b87f11913fa6e98702dfadc5587659d860 |
| lab/training_update_acceptance.py | affa1a3f2f4c14e7fbbb02adf56e62eea927ec0ce48cd95b52fd9bb961b7787b |
| docs/saas/TREINAMENTO.md | 0333df55ad0abeabed709cb69e47556808b19cb058fa1af868a9fd9c3d08be5f |
| companies/platform/sectors/people/tools/saas/training/web.py | 4a4df1ea36d0d5330665a37fdcbba2362c24f72a357350f0e59e6a2c8c4ebfc7 |
| companies/platform/sectors/people/tools/saas/training/web_views.py | 9877490f6c3495862d21874fbc5b934f165ae58bbd8f8e0c5f38c7be7c58f9e4 |
| guardian-training-demo.py | b5a474cc1fdaa947f2192ade3e32a78586df88ef87493e66053d83f870d2697c |
| tests/saas/training/test_web.py | 27d6f019baf7d2c86f53bb6b9cebbfef4b616046256a1c2a57bf8f5f6198dddb |
| tests/saas/training/test_demo.py | 727620e44eb9fb1ee9de1ecc72bcb385ff5ecafeb9c0c6869fe2de0bbc50b0aa |
| lab/training_browser_acceptance.py | a8b9c3dfb48e5d59146f6ede92c7ef774e85cea1582603aebab1d70655b47603 |

## incident-response

Atendimento interno por caso, com triagem assinada e acompanhamento de alertas via Platform.

Testar sessão, isolamento de organização, equipe, expiração e referência de evidência antes do piloto.

Contrato atual:

```json
{
  "schema": "sg.company.v1",
  "id": "response",
  "name": "Guardian Response",
  "version": "0.1.0",
  "api": "sg.company.response.v1",
  "sectors": {
    "incidents": "implemented",
    "alerts": "implemented"
  },
  "state_ownership": [
    "Private incident cases and operation history"
  ],
  "shared_contracts": [
    "Platform accounts and signed fleet diagnostics"
  ],
  "deployment": "Internal operator CLI on the Controller",
  "documentation": "companies/response/README.md",
  "test_battery": "response"
}
```

| Arquivo | SHA-256 |
|---|---|
| companies/response/company.json | b48922c611b5fc4901740b5307177ee65e44bee6310bb223b4339ceed57a9cd0 |
| companies/response/api.py | 67e09ddb2bc4063f903029201c5a49acf27ebe3ba02943a923457f1d18407565 |
| companies/response/sectors/incidents/cli.py | 492943d002d66c1ece7f02ecc2614ff16e43b0fd444b12d2cfed15ca3d256592 |
| companies/response/sectors/incidents/service.py | 8f535079287159f26d1be8006e9c6c821b9532d8712ad7d6207a87e5376ddaf0 |
| companies/response/sectors/incidents/store.py | 8a95bbbb7bfc715d8fe64290bde584b118ac426cc83dcffb4d6dde049abe2b37 |
| companies/platform/api.py | 9b0badf217c6ef5e1346407078aab4b43357801b1203ac61ce536e2898696595 |
| tests/response/test_incidents.py | c0ab95bde1bcb6749f3915e7e5539fbf6ae06b9396a8aa6ce43877daa0c48ac0 |
| tests/test_holding_architecture.py | 8a8e8ecbe0c23cab0ba6cabe10fe12e7641268fa01dd385f3aeef4fa59274ac5 |
| companies/response/README.md | a4c57c923ed6c2b351f8d282f8b06c343222b46728ab4784467fe1464bef702a |

## commerce-billing

Cobrança e fiscal apenas em simulação autenticada; ativação real bloqueada

Local validation only; independent bank/fiscal and guest qualification remain required.

Contrato atual:

```json
{
  "schema": "sg.commerce.contract.v1",
  "mode": "simulation_only",
  "currency": "BRL",
  "amount_unit": "integer_cents",
  "calendar": "monthly_UTC_anchor",
  "grace_days": 7,
  "authorization": "Existing Platform authentication; writes/worker require platform administrator; organization read is scoped",
  "provider_contract": "create(key, amount) must be idempotent; lookup(reference) authoritative; no client-declared paid status",
  "fiscal": "not_configured by default; simulated documents explicitly lack fiscal validity",
  "state": "commerce.sqlite3 outside source, private directory and files",
  "limits": [
    "No live provider or municipal integration",
    "No real bank charge or authorized NFS-e",
    "No production timer or machine quota enforcement",
    "No SG08 or broker authorization change"
  ]
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/commerce-contract.json | ee5814dcf5c3ee03826d3461e984d9840615c55cc48ae10065fee8ea3e87e96a |
| companies/commerce/api.py | 4237f28716e5fa004ba59b36acacad43709ff4ac9470f408723d30b0a6bee1ec |
| companies/commerce/sectors/billing/service.py | 8e2679b367c7ac4548c87862ca58df4224f2e773d086aeaa258f890f2e045141 |
| companies/commerce/sectors/billing/store.py | 060958231869d977237f1ae82a1d79eac36e3cc538deb3f04e8ec9ce032b824e |
| companies/commerce/sectors/billing/providers.py | 6a17c2e48ae599c83132c4f8b70ad3697dafa6a74569983fe9fbf254ab97374b |
| companies/commerce/sectors/billing/cli.py | dfa8d018ea6824b6867000f50a16648e6d1907d6621d38bf4e80448d4f1b81fa |
| companies/commerce/sectors/invoicing/fiscal.py | 3f5277128728adc5f694e2a1ab9f9ae725726a1a14f1ff72f132591439ce4eca |
| tests/commerce/test_billing.py | 7e41b4a60a63621bb677d8130ae5b19e20e86af4c1b8059a80b1dcae5d6c8aec |
| docs/saas/COBRANCA-E-REPLICAS.md | 91a1b33711f1502b143a8b10001f38f42af890282b8b653d6009c077500d47a7 |

## labs-replicas

Preparar overlay e cloud-init sem copiar segredos ou iniciar VM

Local validation only; independent bank/fiscal and guest qualification remain required.

Contrato atual:

```json
{
  "schema": "sg.lab.replica.contract.v1",
  "input": "sg.lab.profile.v1",
  "supported": "Debian 13 amd64",
  "operation": "Explicit preparation of qcow2 overlay and cloud-init ISO from operator-approved clean base/hash",
  "approval": "Each package/service requires operator allowlist",
  "result": "prepared_not_booted; representative_only",
  "excludes": [
    "customer disk",
    "application data",
    "credentials",
    "production Agent identity"
  ],
  "qualification": "Boot, actual OS/kernel/package versions, applications, persistence and rollback must be verified separately"
}
```

| Arquivo | SHA-256 |
|---|---|
| intelligence/replica-contract.json | d143e671cbd0ee37ea301b17fb32ee6deddb4a606ae2800600cab1782bd65c4d |
| companies/labs/api.py | 3603e43d9492b4de8b859ea504a5a217c09eb8f6932c68ef1f9559199beaf991 |
| companies/labs/profiles.py | 0c35e7effd1a17f00e41cde90a5fc6a2f9fab9357f1f75ee0e705c6e6c5f99bf |
| companies/labs/sectors/replicas/builder.py | a11ccaf1d0134161ee427fdfc2b76d7c4f14c96724e43576fa0410637e6cf7f8 |
| companies/labs/sectors/replicas/cli.py | 953b44158b6d6be7295d01ee351f9d96e8fd98121dc93dfab6cc025433d6a923 |
| tests/test_replicas.py | 142c9f3cb542cf69a06923e2f53bd10bbdc3ca2612b468bc135bad5f86d56986 |
| docs/saas/COBRANCA-E-REPLICAS.md | 91a1b33711f1502b143a8b10001f38f42af890282b8b653d6009c077500d47a7 |

## Manutenção

Ao alterar um componente, consulte impacto, leia os arquivos indicados, atualize contratos e vínculos quando necessário, execute os testes apropriados e regenere esta documentação. O CI rejeita documentação gerada desatualizada. Hashes detectam mudança de conteúdo, mas não provam que o catálogo de dependências continua completo.

A medição compara bytes UTF-8 do contexto compacto, dos arquivos selecionados e dos arquivos Python rastreados no Git. Não mede tokens de um modelo nem custo real de uma tarefa. Não há comprovação de economia de tokens ou de taxa de acerto da IA neste piloto; isso exige tarefas equivalentes com modelo e tokenizer definidos.
