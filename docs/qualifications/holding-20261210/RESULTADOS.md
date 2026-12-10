# Refatoração em quatro empresas — 0.4.0-dev.8

**Resultado: validação local aprovada. Nenhum commit, staging ou push nesta rodada.**

| Empresa | Responsabilidade | Implementações realocadas |
|---|---|---:|
| Guardian Platform | Systems e SaaS, hardening, Controller/Agent, contas, treinamento, interface e entrega | 174 |
| Guardian Labs | Laboratório, VMs, cenários e ensaios | 23 |
| Guardian Audit | Diagnósticos, integridade das evidências e critérios de aprovação | 72 |
| Guardian Commerce | Licenciamento existente; cobrança e faturamento planejados | 2 |

## O que mudou

271 implementações passaram a ter uma única fonte editável em `companies/EMPRESA/sectors/`. Os caminhos antigos são entradas de compatibilidade. APIs locais, manifestos, responsabilidades de dados e baterias de teste foram definidos por empresa. O inventário verifica propriedade dos arquivos, implementações e importações entre empresas. Os comandos de cliente continuam válidos.

Das 271 implementações realocadas, 268 conservaram exatamente os bytes. As 3 adaptações estão listadas em `evidencias/migration.json`: identidade do runtime inclui as novas pastas, contexto de desenvolvimento resolve a fonte da empresa e índice de estado descreve a holding. O seletor de testes trata caminhos novos e conserva os guards.

181 arquivos de segurança, instalação e execução isolada foram preservados por hash, incluindo broker, SDK criptográfico, autorização, SG08, runtime privilegiado e fontes copiadas sozinhas às VMs. As 70 portas de biblioteca existentes ficaram explícitas. Nenhum teste ou rollback foi removido.

O novo empacotador exporta a árvore de trabalho com manifesto por arquivo sem exigir commit. Discos e estado privado são recusados; seis tons sintéticos históricos públicos permanecem por hash.

## Evidências

| Verificação | Resultado |
|---|---|
| Suíte completa | 1.943 aprovados, 3 ignorados, nenhuma falha |
| CLI de treinamento, Python 3.13 | 13 verificações, 22 comandos |
| Operações SaaS com dois processos Agent | 13 verificações, 29 comandos |
| Navegador real em container | 11 verificações |
| Instalador offline Controller e Agent | 14 verificações incluindo atualização e rollback |
| Propriedade de arquivos / fronteiras / cápsulas | Aprovadas |

O instalador foi exercitado de verdade em prefixos temporários: instalar dev7, provisionar identidades, verificar auditoria assinada, atualizar para dev8, verificar as quatro empresas instaladas, executar nova auditoria, voltar à dev7 e reativar dev8. Os hashes do estado e das identidades permaneceram idênticos durante as trocas de código. O problema encontrado no inventário instalado — dependência de Git — foi corrigido usando o manifesto já guardado pelo instalador e recebeu teste de regressão.

**Limites:** não houve nova VM, instalação root de hardening, SSH ou reboot. A qualificação nativa anterior não foi transferida para dev8. O navegador headless usou sandbox desativado apenas no container sintético; isso não altera o programa ou a configuração do cliente. Cobrança automática, emissão fiscal e motor de clonagem continuam pendentes. A separação é modular e contratual, com SDKs preservados, sem implantação de quatro microsserviços.

Runtime testado: `be2174e3389f87ad14a929808868af45bd6ac0d3fa6f037036c5368a2e64bc54`.

## Como conferir

```bash
python3 guardian-holding.py check
python3 -m companies.platform about
python3 -m companies.labs about
python3 -m companies.audit about
python3 -m companies.commerce about
```

A orientação completa, os comandos por empresa e as limitações estão em `docs/ARQUITETURA-4-EMPRESAS.md`. A saída para máquinas é `resultado.json`; os logs/JUnit e relatórios funcionais estão em `evidencias/`.
