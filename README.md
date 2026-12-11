# Server Guardian

## Confira seu Debian em uma máquina

Na pasta do projeto, abra o terminal e execute o diagnóstico de leitura:

```sh
python3 guardian.py
```

Veja quais configurações já atendem à referência e quais precisam de revisão. Para salvar o diagnóstico em formato de máquina, use `python3 guardian.py --json`.

## Escolha como você quer testar

Siga **um** dos caminhos abaixo. Você não precisa concluir os anteriores.

| Caminho | Para quem serve | Começar |
|---|---|---|
| **1. Laboratório com Vagrant** | Quero criar uma VM de laboratório | [Teste com Vagrant](docs/TESTE-VAGRANT.md) |
| **2. Uma única máquina** | Quero testar no meu próprio Debian ou Ubuntu, sem Vagrant | [Primeiro teste local](docs/TESTE-UMA-MAQUINA.md) |
| **3. Várias máquinas** | Quero usar um Controller para acompanhar outras máquinas | [Teste de frota](docs/TESTE-VARIAS-MAQUINAS.md) |

**Está no Debian 13 com interface gráfica? Comece pelo caminho 2.** Ele também serve para Debian sem interface gráfica e Ubuntu 24.04. O primeiro diagnóstico apenas lê informações. A alteração de hardening fica em uma etapa separada, com explicação do impacto e confirmação.


**Perfis na dev.14:** [executar avaliações parciais em ordem, com alertas e continuidade](docs/security/EXECUTAR-PERFIS.md). CIS L2, STIG, NIST High, PCI e ISO; sem remediação automática nem afirmação de conformidade integral.
**Escolha de segurança na dev.13:** [assistente local de perfis, impactos e conflitos](docs/security/PERFIS-E-CONFLITOS.md). Prévia HTML/JSON e integração optativa ao fluxo existente; referências externas ainda não certificadas nem implementadas integralmente.
**Segurança na dev.12:** [roteiro Debian 13 com referência temática SecurityX](docs/security/DEBIAN-SECURITYX.md): diagnóstico local, evidências pendentes e delegação explícita ao workflow existente. Não representa certificação CompTIA ou conformidade total.

**Labs na dev.11:** [assistente local de cenários](docs/lab/ASSISTENTE-LOCAL.md), com revisão, consentimento para geração e exportação separada, sem transmissão externa. Inclui 14 perfis setoriais e coleta de metadados selecionados.

**Labs na dev.10:** [empresas fictícias por setor com Faker, Prism e integração de grafos AMLSim](docs/lab/DADOS-SINTETICOS.md). JSON/CSV/SQLite, exemplos HTTP locais e ensaio de rollback de dados. Não é homologação de aplicações de clientes ou simulação Java completa.

[CI enxuto e política de arquivos](docs/CI-ENXUTO.md): uma versão atual do código, sem ZIPs antigos ou discos de VM; validação automática em um único job.

**Confira a segurança de uma máquina, revise uma melhoria e aplique somente o que você aprovar.** O projeto está em fase piloto. Comece por um teste pequeno antes de usar em uma máquina importante.

**Novo na dev.9:** [cobrança e documentos em simulação, mais preparação de réplicas](docs/saas/COBRANCA-E-REPLICAS.md). Experimente `python3 -m companies.commerce billing demo`: sem cadastro externo, dinheiro real ou validade fiscal. O preparador de réplicas não inicia VMs.

[Resultados da dev.9](docs/qualifications/commerce-replicas-20261210/RESULTADOS.md): 1.959 testes aprovados e limites de ativação bancária, fiscal e de boot das réplicas.

**Organização da dev.8:** [quatro empresas com setores próprios](docs/ARQUITETURA-4-EMPRESAS.md): Guardian Platform (Systems e SaaS juntos), Labs, Audit e Commerce. Os comandos existentes continuam válidos. Esta entrega de refatoração é local, sem commit ou publicação.

[Resultados da dev.8](docs/qualifications/holding-20261210/RESULTADOS.md): 1.943 testes aprovados, instalação, atualização e rollback de Controller/Agent em prefixos isolados. Esta rodada não inclui nova homologação nativa com reboot.

**[Baixar o pacote do seu sistema](docs/VERSOES-DISPONIVEIS.md)** · [Resultados atuais e pendências Ubuntu](docs/STATUS-UBUNTU-20261203.md).

[SaaS pelo CLI: organizações, usuários e permissões](docs/saas/CLI.md). Primeiro bloco local validado no CLI do ambiente Debian 13; serviço SaaS online e GUI ainda não implantados. [Regras aprovadas](docs/saas/PRINCIPIOS-E-IMPLEMENTACAO.md). A versão local 0.4.0-dev.4 acrescenta [cadastro de máquinas, saúde da frota, relatórios e operações por grupos](docs/saas/OPERACOES.md), pelo CLI e HTML estático; leia os limites de homologação.

**Novo na 0.4.0-dev.7:** [treinamento contínuo com campanhas aprovadas, caixa de teste, relatos, reforço e relatórios](docs/saas/TREINAMENTO.md). CLI e portal local; nenhum envio real ou serviço público foi ativado. O [roteiro de pessoas e governança](docs/saas/PROXIMO-BLOCO-PESSOAS.md) permanece registrado para os próximos incrementos.

[Resultados da validação local e pendências para o piloto](docs/qualifications/training-20261210/RESULTADOS.md).

Para experimentar o treinamento sem cadastro externo, na pasta do projeto:

```bash
python3 guardian-training-demo.py --output "$HOME/guardian-treinamento-demo-001" --serve
```

Abra `http://127.0.0.1:8777` no mesmo PC. As credenciais aleatórias ficam no arquivo privado indicado pelo comando. O laboratório não aplica hardening nem envia mensagens externas.

## Resposta a incidentes

A [Guardian Pentest](companies/pentest/README.md) define os cenários de avaliação em laboratório.

A [Guardian Response](companies/response/README.md) oferece uma CLI interna para abrir casos, coletar diagnóstico em Agents cadastrados e registrar contenção e recuperação.

## Diagnóstico rápido, sem cadastro

Na pasta do projeto, execute:

```bash
python3 guardian-diagnostics.py --output /tmp/guardian-diagnostico-001
```

Abra o HTML indicado no terminal. Esse comando apenas lê informações de atualizações automáticas, portas, SSH, privilégios e arquivos críticos; não instala pacotes, fecha portas ou reinicia. A pasta de saída precisa ser nova. [Entenda resultados, papéis e janela de manutenção](docs/saas/DIAGNOSTICO.md). [Acesso, logs e ensaio de restauração](docs/saas/ACESSO-INTEGRIDADE.md).

## Foco atual: Debian 13

O desenvolvimento está concentrado em **Debian 13 GUI e CLI**. O trabalho Ubuntu está preservado e pausado. [Confira o estado real e os relatórios](release/acceptance-results/relatorio.html): Ubuntu Server passou no escopo testado; Ubuntu Desktop continua parcial.

A versão **0.4.0-dev.6** passou por [nova validação em Debian 13 com GNOME](docs/qualifications/debian-gui-dev6-20261209/RESULTADOS.md): atualização dos dois papéis, cinco controles, três reboots, persistência, rollback, painel e relatórios no navegador. O relatório informa o escopo e as pendências; não é certificação de todos os programas ou do hardware do seu PC.

A dev.7 acrescentou o módulo de treinamento e a dev.8 reorganizou o projeto em quatro empresas, ambas com validação local própria. A homologação nativa da dev.6 permanece histórica e não aprova automaticamente o novo runtime.

## O que você vai conseguir conferir

1. Abrir o diagnóstico em linguagem legível.
2. Conferir uma melhoria disponível e seu efeito.
3. Aplicar um ajuste aprovado, quando necessário.
4. Reiniciar e verificar se a configuração permaneceu.
5. Testar a restauração da configuração anterior.

Cada guia indica **onde executar**, **o que deve aparecer** e **quando parar para resolver um erro**. Os arquivos de resultado devem ser conservados para diagnóstico e recuperação.

A próxima versão tem um [diagnóstico de instalação simplificado e uma matriz comum dos quatro sistemas](docs/ALINHAMENTO-QUATRO-SISTEMAS.md). Ela permanece em desenvolvimento até concluir a homologação do mesmo código em todos.

## Antes de começar

- Extraia o pacote em uma pasta nova. No gerenciador de arquivos, abra essa pasta e escolha **Abrir no terminal**. Você deve encontrar `guardian.py` e a pasta `hardening`.
- Se a entrega tiver `SHA256SUMS`, confira-o conforme o guia. O ZIP do código fica dentro de algumas entregas: nesse caso, extraia também `server-guardian.zip`.
- Não há usuário ou senha padrão. Quando um comando começar com `sudo`, use a senha da sua conta administrativa; ela não aparece enquanto você digita.
- Instalações existentes conservam suas identidades e dados. Se houver conflito, pare e guarde a mensagem. Não apague chaves, journals ou backups para tentar novamente.

## Qual interface vou usar?

O primeiro teste local usa o terminal e mostra um diagnóstico legível. O **painel web do Controller** existe e permite consultar máquinas e relatórios no navegador depois de preparar as conexões e o login. A preparação completa de uma frota ainda exige um administrador; ela não é automática pela interface.

Relatórios de grupos têm HTML para leitura e JSON para automação. O teste local inicial guarda um diagnóstico em texto e recibos assinados em JSON. Consulte os resultados esperados do seu caminho, em vez de procurar uma senha de laboratório.

## Sistemas e limites

O foco atual é **Debian 13 com e sem interface gráfica**. Os adaptadores e relatórios de Ubuntu 24.04 Server e Desktop estão preservados, com os testes pausados. A instalação não significa que todas as aplicações de uma máquina já foram verificadas. Os testes nativos têm escopos próprios; leia o relatório da entrega que você está usando.

O catálogo integrado inclui cinco controles de kernel. Um valor já protegido não deve ser reduzido para provocar uma alteração. Ganhos de pontuação dependem do estado inicial e da auditoria usada; não há promessa de nota máxima Lynis ou certificação CIS.

O laboratório Vagrant incluído usa Ubuntu 22.04 e libvirt, com bootstrap antigo de DNSSEC/DoT e auditoria assinada. Ele é um caminho separado; não é uma VM Debian GUI nem equivale aos testes recentes nas quatro plataformas.

## Precisa de ajuda?

[Resolver os primeiros erros](docs/TESTE-UMA-MAQUINA.md#se-algo-der-errado) · [Escolher o caminho novamente](TESTAR.md) · [Limites e resultados da homologação](docs/RESULTADOS-HOMOLOGACAO-1.2.0.md)

## Depois do primeiro teste

- [Executar por etapas, blocos ou seleção completa](docs/MODOS-DE-EXECUCAO.md).
- [Consultar eventos no terminal](docs/CENTRAL-DE-EVENTOS-CLI.md) ou [no painel](docs/CENTRAL-DE-EVENTOS.md).
- [Atualizar e recuperar uma instalação](hardening/ATUALIZAR.md).
- [Entender o piloto e recolher feedback](PILOTO.md).
- [Contribuir com um controle de hardening](controls/CONTRIBUTING.md).
- [Manter o projeto com contexto reduzido e testes resumidos](docs/OTIMIZACAO-CONTEXTO.md).
- [Referência técnica de Controller, Agent e grupos](docs/PRIMEIRO-CICLO-FROTA.md).

Não use os scripts experimentais ou de injeção de falhas como comandos de instalação no seu computador. As referências técnicas e os resultados históricos ficam disponíveis para quem precisar investigar além do primeiro ciclo.

[Testes rápidos, por blocos, intensos e reboot de VMs](docs/lab/BATERIAS-E-REBOOT.md): `python3 guardian-verify.py --tier quick --output PASTA_NOVA_FORA_DO_CODIGO`. O comando de bateria não cria VM nem reinicia seu PC.
