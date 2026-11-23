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
    "debian"
  ],
  "version": "1.1.0",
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
    ]
  },
  "rationale": "Reduz a divulgação de endereços do kernel, inclusive em interfaces privilegiadas. Pode limitar depuração, profiling e ferramentas que dependem de símbolos do kernel; revisar essas aplicações antes de aprovar. Configuração persistente, com backup e recuperação pelo journal; a restauração após outro boot exige nova reinicialização e conferência."
}
```

| Arquivo | SHA-256 |
|---|---|
| controls/SG-03-KPTR.json | c6cfdb4b55b1994240d563136d7483c8b7c423ce32e62a1826165c950335b356 |
| tools/persistent_sysctl.py | 7f956df4a1e96aeaf97ff9f339bdbf3f0a8354e207d10fac7c14869fe23e05e1 |
| tools/sysctl_engine.py | 6c052c60cd11243f013bef3042820887e637217fadb5959eb8527b1b5a633aa9 |
| tools/control_broker.py | 38dcc7609417f7d7f2eac9176298ba56aa07d985880a7b8df11977cd8799806b |
| tools/control_plans.py | d83ab11df8621c20147344ba737ba7059e9a2d4ab8410200c717dfa4c331bd25 |
| tests/test_persistent_sysctl.py | 2bfbd198bb7725c66d28a1e9c920cdaa6f3085cb31e63c3f271b720697f92130 |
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
| lab/reference_api/tests/test_api.py | e0c35fac6605ed4ca6d04f11af5c3761485ca0d19faf8d800b665b2e8333013e |
| lab/api_vm_acceptance.py | 46ac5367048bb419e03974e051c24ec7943b4b76fb613c5bd676eedf2b9245f7 |
| lab/reference_api/README.md | a14cd8aef38dbe0b75d35e14645952348fc48e59f8be8bfc8ed749745e6ae401 |
| lab/RESULTADOS-API.md | 0fdd411657b077adae8c08714986bd9ce299e8a4dc6ca6ab10898113b6f45c2c |

## Manutenção

Ao alterar um componente, consulte impacto, leia os arquivos indicados, atualize contratos e vínculos quando necessário, execute os testes apropriados e regenere esta documentação. O CI rejeita documentação gerada desatualizada. Hashes detectam mudança de conteúdo, mas não provam que o catálogo de dependências continua completo.

A medição compara bytes UTF-8 do contexto compacto, dos arquivos selecionados e dos arquivos Python rastreados no Git. Não mede tokens de um modelo nem custo real de uma tarefa. Não há comprovação de economia de tokens ou de taxa de acerto da IA neste piloto; isso exige tarefas equivalentes com modelo e tokenizer definidos.
