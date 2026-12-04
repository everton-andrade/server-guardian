# Server Guardian

**Confira a segurança de uma máquina, revise uma melhoria e aplique somente o que você aprovar.** O projeto está em fase piloto. Comece por um teste pequeno antes de usar em uma máquina importante.

**[Baixar o pacote do seu sistema](docs/VERSOES-DISPONIVEIS.md)** · [Resultados atuais e pendências Ubuntu](docs/STATUS-UBUNTU-20261203.md).

## Foco atual: Debian 13

O desenvolvimento está concentrado em **Debian 13 GUI e CLI**. O trabalho Ubuntu está preservado e pausado. [Confira o estado real e os relatórios](release/acceptance-results/relatorio.html): Ubuntu Server passou no escopo testado; Ubuntu Desktop continua parcial.

## Escolha como você quer testar

Siga **um** dos caminhos abaixo. Você não precisa concluir os anteriores.

| Caminho | Para quem serve | Começar |
|---|---|---|
| **1. Laboratório com Vagrant** | Quero criar uma VM de laboratório | [Teste com Vagrant](docs/TESTE-VAGRANT.md) |
| **2. Uma única máquina** | Quero testar no meu próprio Debian ou Ubuntu, sem Vagrant | [Primeiro teste local](docs/TESTE-UMA-MAQUINA.md) |
| **3. Várias máquinas** | Quero usar um Controller para acompanhar outras máquinas | [Teste de frota](docs/TESTE-VARIAS-MAQUINAS.md) |

**Está no Debian 13 com interface gráfica? Comece pelo caminho 2.** Ele também serve para Debian sem interface gráfica e Ubuntu 24.04. O primeiro diagnóstico apenas lê informações. A alteração de hardening fica em uma etapa separada, com explicação do impacto e confirmação.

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

O foco atual é **Debian 13 com e sem interface gráfica** e **Ubuntu 24.04 Server e Desktop**. A instalação não significa que todas as aplicações de uma máquina já foram verificadas. Os testes nativos têm escopos próprios; leia o relatório da entrega que você está usando.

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
- [Referência técnica de Controller, Agent e grupos](docs/PRIMEIRO-CICLO-FROTA.md).

Não use os scripts experimentais ou de injeção de falhas como comandos de instalação no seu computador. As referências técnicas e os resultados históricos ficam disponíveis para quem precisar investigar além do primeiro ciclo.
