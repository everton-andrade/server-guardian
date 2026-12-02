# Versões disponíveis para testes

A versão atual usa **um código compartilhado** para os quatro perfis ativos, com configurações e validação próprias por sistema. Não existem quatro forks independentes. O arquivo da base congelada mantém SHA256 `2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d`.

| Sistema | Código mais recente | Situação da validação |
| --- | --- | --- |
| Debian 13 com GNOME | Base sg-base-20261201-01 | Concluída no escopo emulado: três modos, persistência e rollback, 15 reboots de hardening mais um de desativação. Perfil isolado do Epiphany; estabilidade multitab não homologada. |
| Debian 13 CLI | Mesma base | Concluída em VM genericcloud limpa, sem ambiente gráfico: CLI instalada, três modos, 19 reboots, rollback e atualização/reversão. Não é instalação pela ISO nem frota com várias VMs. |
| Ubuntu Server 24.04 | Mesma base, para testes | Cinco controles do catálogo têm homologação histórica de 27/11. A base completa atual com interface/eventos ainda aguarda nova homologação Ubuntu. |
| Ubuntu Desktop 24.04 | Mesma base, para testes | Há preparação de ambiente; fechamento nativo da base atual permanece pendente. |

## Download

- [Pré-release com todos os arquivos](https://github.com/everton-andrade/server-guardian/releases/tag/piloto-20261202-base-unificada).
- [Código comum atualizado](https://github.com/everton-andrade/server-guardian/raw/refs/heads/main/release/artifacts/server-guardian-sg-base-20261201-01.zip).
- [Entrega Debian CLI com relatório e instruções](https://github.com/everton-andrade/server-guardian/raw/refs/heads/main/release/downloads/server-guardian-debian13-cli-20261202.zip).
- [Entrega Debian GUI com relatório e instruções](https://github.com/everton-andrade/server-guardian/raw/refs/heads/main/release/downloads/server-guardian-debian13-desktop-etapa2.zip).
- [Pacote histórico do catálogo 1.2.0](https://github.com/everton-andrade/server-guardian/raw/refs/heads/main/release/downloads/server-guardian-catalogo-historico-20261127.zip).

O pacote histórico é o ZIP obtido do GitHub no commit 77de40d, com ciclo de instalação verificado e fontes do catálogo da rodada anterior. Sua versão é anterior à central de eventos atual. A execução nativa do catálogo usou o artefato cdc1ce...; os hashes e o escopo completos constam em RESULTADOS-HOMOLOGACAO-1.2.0.md e qualifications/catalog-1.2.0/sources.json. Não se transfere automaticamente aquela homologação para toda funcionalidade nova.

## Instalação e uso

O código e o instalador são os mesmos para Debian e Ubuntu. Instale o papel necessário conforme [primeiro ciclo funcional](../INICIO-RAPIDO.md); para Debian CLI, siga o [guia da entrega testada](DEBIAN-CLI-TESTADO.md); para Debian GUI, siga o [guia de abertura do painel](DEBIAN-GUI-TESTADO.md). Identidades, confiança SSH e grupos exigem configuração explícita antes do hardening. Não há senha padrão nem cadastro automático de Agents pela instalação do pacote.

Os modos completo, em blocos e passo a passo são campanhas da CLI; [guia](MODOS-DE-EXECUCAO.md). O painel web e os comandos compartilham estado e regras de autorização.

O código Git incorpora documentação de publicação mais recente que o ZIP congelado. As fontes de execução são comparadas ao manifesto dessa base; documentos de planejamento não alteram os resultados anteriores. O JSON [platforms.json](../release/platforms.json) fornece a mesma distinção para automação.

Ubuntu Server 22.04, Rocky Linux e seus resultados permanecem no histórico, com suas adaptações preservadas no código. Não foram adicionados à fila ativa. Não foram executadas novas VMs Ubuntu neste fechamento nem publicados discos, credenciais ou bancos privados.
