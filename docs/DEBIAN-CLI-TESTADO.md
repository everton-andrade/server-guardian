# Debian 13 CLI testado

[Baixe o ZIP completo](https://github.com/everton-andrade/server-guardian/raw/refs/heads/main/release/downloads/server-guardian-debian13-cli-20261202.zip) e extraia em uma pasta nova. Comece por `relatorio.html` e siga `USAR-DEBIAN-CLI.md` dentro da entrega.

A rodada da imagem oficial genericcloud limpa concluiu três modos, 19 reboots, 273 checks HTTP/PostgreSQL e 32 checks CLI. [Resultados, verificadores e limites](qualifications/debian13-cli-20261202/README.md).

A instalação do programa, cadastro de identidades/SSH/grupos e aplicação do hardening são etapas distintas. Não há senha padrão nem onboarding automático. O estado privado deve ter modo 0700. A implantação entre máquinas distintas continua exigindo teste próprio.

O código comum é o mesmo já publicado; esta atualização acrescenta a homologação, evidências e documentação. Ubuntu Server e Ubuntu Desktop permanecem os próximos perfis, com homologação nativa da base completa atual pendente.
