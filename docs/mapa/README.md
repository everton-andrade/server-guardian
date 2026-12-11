# Mapa do Server Guardian

[Encontrar uma pasta](#pastas) · [Entender uma operação](#operacoes) · [Escolher um lançador](#lancadores)

Mapa documental. Os códigos identificam etapas para conversas, testes e relatórios. O estado real de uma execução fica no respectivo recibo, journal ou relatório.

## Como as partes se encontram

```mermaid
flowchart TD
    U["Operador"] --> C["Platform · Controller"]
    C -->|pedido autorizado| A["Agent e broker no alvo"]
    A -->|resultado e recibo| C
    L["Labs · VM com aplicação fictícia"] -->|antes, ativo e restaurado| V["Audit · avaliação e evidências"]
    T["Pentest · critérios dos cenários"] --> L
    C -->|observações da máquina| R["Response · caso autorizado"]
    M["Commerce · licença e cobrança simulada"] -->|situação do plano| C
```

Para seguir uma mudança em uma frota, comece em [Cadastrar máquinas](fluxo-frota.md), passe por [Revisar a campanha](fluxo-hard.md) e abra [Executar pelo broker](fluxo-broker.md). Para conferir a segurança em uma VM, siga [Homologar Debian](fluxo-lab.md).

<a id="pastas"></a>
## Encontrar uma pasta

**395 pastas versionadas em 16 ramos.** A revisão de partida foi `e268d0f`. A contagem inclui a pasta deste mapa. Cada ramo lista todos os seus descendentes por caminho completo.

| Ramo | Pastas | Finalidade |
|---|---:|---|
| [.github](pastas-github.md) | 2 | Verificar mudanças e distribuir versões pelo GitHub Actions |
| [blocks](pastas-blocks.md) | 1 | Compor blocos de controles e suas dependências |
| [companies](pastas-companies.md) | 78 | Localizar a empresa responsável por cada setor |
| [controls](pastas-controls.md) | 4 | Definir, contribuir e homologar controles versionados |
| [docs](pastas-docs.md) | 211 | Consultar guias, contratos operacionais e resultados dos ensaios |
| [hardening](pastas-hardening.md) | 5 | Instalar componentes privilegiados e conferir os ciclos publicados |
| [holding](pastas-holding.md) | 1 | Resolver propriedade, caminhos de compatibilidade e contratos entre empresas |
| [intelligence](pastas-intelligence.md) | 1 | Consultar contexto de manutenção e estado da validação |
| [lab](pastas-lab.md) | 5 | Preparar convidados, aplicar perfis experimentais e medir recuperação |
| [modules](pastas-modules.md) | 39 | Consultar módulos numerados e seus pontos de compatibilidade |
| [platforms](pastas-platforms.md) | 1 | Identificar sistemas operacionais e perfis suportados |
| [provisioning](pastas-provisioning.md) | 4 | Preparar a instalação e os serviços do sistema |
| [release](pastas-release.md) | 24 | Consultar metadados, artefatos e aceitação das versões |
| [sg-module00-controller-agent-v0.1](pastas-sg-module00-controller-agent-v0.1.md) | 4 | Comunicar Controller e Agent pelo protocolo SG00 |
| [tests](pastas-tests.md) | 11 | Verificar comportamento, isolamento, integração e recuperação |
| [tools](pastas-tools.md) | 4 | Acessar ferramentas de operação, validação e manutenção |

<a id="operacoes"></a>
## Entender uma operação

Siga as setas ou leia a tabela equivalente em cada página. Os números indicam destinos dentro da mesma operação.

| Fluxo | Responsável | Uso |
|---|---|---|
| [LOCAL · Testar um ajuste em uma máquina](fluxo-local.md) | Platform | Debian 13, assistente local |
| [FROTA · Cadastrar Controller, Agent e grupo](fluxo-frota.md) | Platform | Frota administrada |
| [HARD · Executar uma campanha de hardening](fluxo-hard.md) | Platform | Controles assinados do catálogo |
| [SAAS · Administrar um cliente e sua frota](fluxo-saas.md) | Platform | Controller do cliente |
| [TREINO · Realizar um treinamento](fluxo-treino.md) | Platform | Piloto com caixas locais |
| [REPLICA · Preparar réplica de cliente](fluxo-replica.md) | Labs | Debian 13 amd64, preparação local |
| [DADOS · Criar um cenário fictício](fluxo-dados.md) | Labs | Processamento local |
| [LAB · Homologar Debian CLI ou XFCE](fluxo-lab.md) | Labs | VM descartável e fixture com 100 pedidos |
| [AUDIT · Avaliar postura e evidências](fluxo-audit.md) | Audit com Platform | Diagnóstico e seleção de perfis |
| [PENT · Comparar cenários defensivos](fluxo-pent.md) | Pentest com Labs | Ensaios locais em bancada |
| [RESP · Atender um incidente](fluxo-resp.md) | Response com Platform | Triagem autorizada no Controller |
| [LIC · Verificar uma licença](fluxo-lic.md) | Commerce | Verificação SG08 |
| [COBR · Simular cobrança e emissão fiscal](fluxo-cobr.md) | Commerce com Platform | Simulação local; emissão real bloqueada |
| [CTRL · Contribuir com um controle](fluxo-ctrl.md) | Platform com Labs e Audit | Catálogo versionado |
| [VERSAO · Verificar e distribuir uma versão](fluxo-versao.md) | Manutenção | CI, pacote e atualização |
| [EVENTO · Revisar um alerta do sensor](fluxo-evento.md) | Platform | Sensor e central de eventos |
| [HW · Ensaiar falhas de periféricos](fluxo-hw.md) | Labs | Dispositivos virtuais no Debian CLI |
| [MIG · Migrar a versão de um controle](fluxo-mig.md) | Platform | Migração revisada |
| [BROKER · Executar uma operação privilegiada autorizada](fluxo-broker.md) | Platform | Controller, Agent e broker |
| [BATERIA · Escolher a profundidade de validação](fluxo-bateria.md) | Labs e Audit | Regressão de software |
| [VIGILIA · Conferir detecção no convidado](fluxo-vigilia.md) | Labs e Response | Ensaio em Debian |
| [USB · Localizar dispositivo e alerta USB](fluxo-usb.md) | Platform | Consulta local pelo menu Debian |

<a id="lancadores"></a>
## Escolher um lançador

- `python3 -m companies.pentest` — [`catalogo`](fluxo-pent.md)
- `python3 -m companies.response` — [`web`](fluxo-resp.md), [`incidents`](fluxo-resp.md)
- `python3 -m companies.platform` — [`standards`](fluxo-audit.md), [`saas`](fluxo-saas.md), [`hardening`](fluxo-hard.md), [`diagnose`](fluxo-audit.md), [`version`](fluxo-versao.md)
- `python3 -m companies.labs` — [`scenario`](fluxo-dados.md), [`data`](fluxo-dados.md), [`manage`](fluxo-lab.md), [`replica`](fluxo-replica.md)
- `python3 -m companies.audit` — [`profiles`](fluxo-audit.md), [`security`](fluxo-audit.md), [`diagnose`](fluxo-audit.md), [`qualification`](fluxo-lab.md)
- `python3 -m companies.commerce` — [`distribution`](fluxo-lic.md), [`billing`](fluxo-cobr.md)

### Arquivos de entrada na raiz

- [Testar um ajuste em uma máquina](fluxo-local.md) — [guardian-iniciar.sh](../../guardian-iniciar.sh), [guardian.py](../../guardian.py), [Iniciar Guardian.desktop](../../Iniciar%20Guardian.desktop)
- [Executar uma campanha de hardening](fluxo-hard.md) — [guardian-executar.py](../../guardian-executar.py), [guardian-ops.py](../../guardian-ops.py), [guardian-blocos.py](../../guardian-blocos.py)
- [Administrar um cliente e sua frota](fluxo-saas.md) — [guardian-saas.py](../../guardian-saas.py)
- [Realizar um treinamento](fluxo-treino.md) — [guardian-training-demo.py](../../guardian-training-demo.py)
- [Homologar Debian CLI ou XFCE](fluxo-lab.md) — [guardian-acceptance.py](../../guardian-acceptance.py), [lab.sh](../../lab.sh), [Vagrantfile](../../Vagrantfile)
- [Revisar um alerta do sensor](fluxo-evento.md) — [guardian-eventos.py](../../guardian-eventos.py)
- [Avaliar postura e evidências](fluxo-audit.md) — [guardian-diagnostics.py](../../guardian-diagnostics.py), [guardian-security.py](../../guardian-security.py), [guardian-security.sh](../../guardian-security.sh), [guardian-profiles.py](../../guardian-profiles.py), [guardian-standards.py](../../guardian-standards.py), [guardian-usg.py](../../guardian-usg.py)
- [Verificar e distribuir uma versão](fluxo-versao.md) — [guardian-test.py](../../guardian-test.py), [guardian-install.py](../../guardian-install.py), [guardian-setup.py](../../guardian-setup.py), [guardian-version.py](../../guardian-version.py), [guardian-dev.py](../../guardian-dev.py), [guardian-holding.py](../../guardian-holding.py), [guardian-platform.py](../../guardian-platform.py)
- [Migrar a versão de um controle](fluxo-mig.md) — [guardian-migrate.py](../../guardian-migrate.py)
- [Escolher a profundidade de validação](fluxo-bateria.md) — [guardian-verify.py](../../guardian-verify.py)

## Qual resultado posso apresentar?

- **Homologação em VM.** Na referência Debian 13, o CLI mediu 84 e o XFCE mediu 79 no Lynis. Consulte o [escopo, reboot e rollback](../qualifications/REFERENCIAS-DEBIAN.md).
- **Operação disponível.** O cadastro de clientes, a consulta de diagnósticos e a triagem dependem do papel, do escopo autorizado e das máquinas cadastradas.
- **Simulação.** Cobrança e emissão fiscal usam registros fictícios. As integrações reais continuam pendentes. O preparo de réplica entrega arquivos para o Labs testar.
- **Referências históricas.** Os ramos Ubuntu e Rocky conservam os resultados da versão e da bancada que produziram cada relatório.

## Manter o mapa

Edite as etapas em [docs/mapa/operacoes.tsv](operacoes.tsv). Preserve cada par operação–número ao alterar uma descrição. Acrescente números intermediários para novas etapas.

Após adicionar arquivos ao índice Git, execute `python3 tools/mapa_projeto.py`. Use `python3 tools/mapa_projeto.py --check` para conferir cobertura, navegação e destinos. Os diretórios locais de cache e os estados privados do operador ficam fora do inventário versionado.
