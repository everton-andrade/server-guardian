# Foco Debian 13 GUI e CLI

Por decisão do proprietário, o desenvolvimento e os próximos testes se concentram em Debian 13 com interface gráfica e Debian 13 CLI. Os adaptadores Ubuntu ficam preservados, sem novas campanhas automáticas de VM.

A rodada [Debian GUI 0.4.0-dev.6](qualifications/debian-gui-dev6-20261209/RESULTADOS.md) atualiza a homologação do runtime em GNOME: dois papéis instalados, cinco controles com persistência/rollback em três reboots, aplicações de desktop e diagnósticos atuais. A execução foi em uma única VM Debian existente. Nenhuma imagem Ubuntu foi restaurada. A homologação CLI mínima da mesma versão continua separada; os testes CLI locais não substituem esse ensaio nativo.

A candidata 0.4.0-dev.1 teve instalação/atualização/rollback dos dois papéis, identidades, cinco controles, persistência/recuperação após boot e API/PostgreSQL verificados nos dois perfis Debian e no Ubuntu Server. A frota de duas VMs também passou. O Ubuntu Desktop ficou parcial, com três fases duravelmente arquivadas e a fase final incompleta. Consulte [o relatório](../release/acceptance-results/relatorio.html).

Isso não é homologação de hardware físico, todos os aplicativos, ISO Desktop, CIS/USG ou nova pontuação Lynis. O gate conjunto dos quatro perfis permanece bloqueado. O foco Debian não transforma a pendência Ubuntu em aprovação; uma política de release exclusiva Debian poderá ser definida em trabalho futuro.

## O que está no Git

Código, adaptadores, testes e evidências públicas. A fonte exata dos ensaios é `release/artifacts/server-guardian-sg-base-20261203-parity1.zip`, SHA256 `2059186c6cd8402fa6fd5f66d806b49b701399852405dbb92d0696880a2e4259`. O checkout acrescenta verificadores e documentação, mantendo o runtime testado.

## O que permanece privado

Imagens, cadeias de discos, chaves SSH/Ed25519 e bancos privados das VMs permanecem no ambiente, separados do repositório público. O backup de código no Git não é backup integral das VMs. Não apagar partes de arquivos ou camadas sem conferir a cadeia necessária à recuperação.

Os testes Ubuntu foram interrompidos por solicitação do proprietário. A retomada precisa de nova instrução. Nenhuma VM é necessária para consultar os relatórios ou instalar o componente local no Debian.
