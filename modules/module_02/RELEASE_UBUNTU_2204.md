# SG02 — Critérios de lançamento (Ubuntu Server 22.04)

## Escopo e compatibilidade

- **Validado neste ciclo:** apenas Ubuntu Server 22.04, máquina Vagrant/libvirt.
- **Arquitetura:** coletores modulares, com campos de erro explícitos e sem escrita em `/etc`.
- **Outras distribuições:** não homologadas. Debian 12, Debian 13 e Ubuntu 24.04 dependem de adaptação, testes e aprovação separados.
- **Modos:** `standard` (sem sudo) e `privileged` (sudo explicitamente autorizado), ambos somente leitura quanto ao alvo.

## Contratos públicos existentes

- `python3 -m modules.module_02` — CLI local e coletores.
- `python3 -m modules.module_02.dual_validation` — cobertura comparativa na VM.
- `python3 -m modules.module_02.evidence_workflow` — capturas antes/depois e evidência sem assinatura.
- `python3 -m modules.module_02.client_final` — relatório correlacionado com escopo declarado (não autorização).
- `python3 -m modules.module_02.release_validation` — gate de liberação na máquina Controller.

## Gate SG02_RELEASE

O status `PASS` exige três verificações:

1. `SG02_FINAL_VALIDATION=PASS passed=3/3 mode=full` — testes, regressões do M00 e smoke tests.
2. `SG02_DUAL=PASS` com `privileged=PASS` — cobertura privilegiada completa; o padrão sem sudo pode ser parcial.
3. `SG02_FINAL_REPORT=PASS coverage=PASS undeclared=0 authorized=no signed=no` — relatório real reconstituído e verificado na VM, no caminho de evidências acordado.

Caso falte qualquer artefato, o gate falhará, sem falsa homologação. `PASS` certifica **somente** as condições acima para a execução observada; não certifica autoria, monitoramento contínuo, assinatura SG02 nem ausência de alterações transitórias.

## Limites de confiabilidade e pendências

- `sg02_signed=no`: assinaturas M00 existentes não assinam automaticamente snapshots SG02.
- `authorization_verified=no`: declarar um caminho de alteração não prova autorização ou autoria.
- Comparações cobrem dois instantes; não detectam todas as alterações transitórias.
- Caminhos indisponíveis e diretórios inacessíveis devem permanecer `PARTIAL`.
- Relatórios e capturas devem ser armazenados em diretório protegido **fora de `/etc`** e preservados em repositório confiável para auditorias futuras.
- Conteúdo confidencial dos caminhos auditados não deve ser inserido em relatórios exportados sem autorização.

## Política de extensão

Novas distribuições precisam de: adaptação dos coletores dependentes de sistema, fixtures de comando/dados para a versão, testes negativos de privilégios, comparação de cobertura `standard`/`privileged`, revisão de caminhos e homologação real. Não liberar outro SO apenas por detectar `/etc/os-release`.
