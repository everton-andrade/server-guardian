# Candidata atual — foco Debian 13

A fonte atual é [0.4.0-dev.1](../release/artifacts/server-guardian-sg-base-20261203-parity1.zip). O mesmo runtime foi testado em Debian 13 GUI/CLI e Ubuntu Server, no escopo dos cinco controles. Ubuntu Desktop permanece parcial e pausado. [Leia o relatório](../release/acceptance-results/relatorio.html) e a [decisão de foco](FOCO-DEBIAN-13.md).

Esse ZIP contém diretamente a pasta de código `server-guardian`. Extraia, abra um terminal nela e execute `python3 guardian-setup.py` para conferir as dependências, sem aplicar hardening. Depois siga o guia de teste em uma máquina. A fonte foi congelada antes dos resultados; o README interno ainda descreve a homologação como pendente. Os resultados posteriores estão no relatório acima.

Os pacotes abaixo são históricos, com suas fontes e limitações originais.

# Pacotes para testar

Escolha seu sistema e baixe o ZIP. Extraia-o, abra o relatório HTML e, para instalar, extraia também o server-guardian.zip interno e siga o README. Não há senha padrão.

| Sistema | Pacote | Validação |
|---|---|---|
| Debian 13 com interface gráfica | [Baixar ZIP](../release/downloads/server-guardian-debian13-desktop-etapa2.zip) | Último pacote Debian GUI qualificado, na fonte original 2356a970…; limites no relatório interno. |
| Debian 13 por terminal | [Baixar ZIP](../release/downloads/server-guardian-debian13-cli-20261202.zip) | Último pacote Debian CLI qualificado, na fonte original 2356a970…; limites no relatório interno. |
| Ubuntu Server 24.04 | [Baixar ZIP](../release/downloads/server-guardian-ubuntu-server-homologacao-20261203.zip) | Dois controles atuais testados; três migrações de legado pendentes. |
| Ubuntu Desktop 24.04 | [Baixar ZIP](../release/downloads/server-guardian-ubuntu-desktop-homologacao-20261203.zip) | Cinco controles testados; homologação gráfica parcial e ocorrência HTTP 503 registrada. |

[Entender os resultados Ubuntu](STATUS-UBUNTU-20261203.md) · [Escolher como testar](../TESTAR.md).

A [fonte congelada mais recente, com README simplificado](../release/artifacts/server-guardian-sg-base-20261203-docs1.zip) é compartilhada. Seus testes nativos Ubuntu estão descritos acima; a validação nativa Debian dessa nova fonte não foi repetida. Os pacotes Debian mantêm sua fonte e evidências originais, sem atribuir a eles resultados de um código diferente.

## Conferir a integridade

Na raiz do checkout:

```bash
(cd release/downloads && sha256sum -c SHA256SUMS)
(cd release/artifacts && sha256sum -c SHA256SUMS)
```

## Histórico Ubuntu R1

[Atualização Ubuntu Server R1](../release/downloads/server-guardian-ubuntu-server-20261202-r1.zip) · [Atualização Ubuntu Desktop R1](../release/downloads/server-guardian-ubuntu-desktop-20261203-r1.zip).

Esses pacotes anteriores registram atualização, interfaces e recuperações no escopo específico de cada relatório. A rodada atual de controles fica nos downloads principais. Não há discos de VMs, credenciais ou backups privados nos pacotes públicos. O [catálogo histórico](../release/downloads/server-guardian-catalogo-historico-20261127.zip) é mantido para rastreabilidade.
