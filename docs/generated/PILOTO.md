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
| lab/persistence_acceptance.py | 866e24083d37e2675b9818526709bf1bf6d9d7d5b5e447640b3e1ca0063670f5 |
| lab/api_vm_acceptance.py | 46ac5367048bb419e03974e051c24ec7943b4b76fb613c5bd676eedf2b9245f7 |
| hardening/PERSISTENCIA.md | 734b408d9bccd6e2b2e58e71d2143b19618f697482172caa879b108cfe8f6806 |
| controls/CONTRIBUTING.md | d4b6be91a879384631d971dadd5a9be321fddf76d7e505726d078c8972bb42de |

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
| tools/fleet_service.py | 8c35945d036254dbdcf217441e30fa613ce7cb2fe78d5179fff467cebfdb4218 |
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

## Manutenção

Ao alterar um componente, consulte impacto, leia os arquivos indicados, atualize contratos e vínculos quando necessário, execute os testes apropriados e regenere esta documentação. O CI rejeita documentação gerada desatualizada. Hashes detectam mudança de conteúdo, mas não provam que o catálogo de dependências continua completo.

A medição compara bytes UTF-8 do contexto compacto, dos arquivos selecionados e dos arquivos Python rastreados no Git. Não mede tokens de um modelo nem custo real de uma tarefa. Não há comprovação de economia de tokens ou de taxa de acerto da IA neste piloto; isso exige tarefas equivalentes com modelo e tokenizer definidos.
