# Debian 13

O alvo desta adaptação é Debian 13 amd64 com Python 3.13 nativo. Debian 12 e outras arquiteturas precisam de evidências próprias. A declaração de suporte de um controle não substitui testes reais nessa distribuição.

## Instalação dos papéis

Parta da pasta do código extraído. Prepare as dependências normais, mantendo a autenticação dos repositórios APT:

```sh
sudo apt-get update
sudo apt-get install -y python3-venv python3-cryptography openssh-client sudo
python3 guardian-platform.py
python3 guardian-install.py --prefix "$HOME/.local/share/server-guardian/controller" install --source "$PWD" --role controller
```

Na máquina que terá o Agent, use outro prefixo e o papel `--role agent`. Identidades, cadastro e acesso SSH continuam explícitos: siga a documentação operacional existente. Instalar o código não cadastra automaticamente máquinas nem autoriza ações privilegiadas.

O broker continua com o instalador existente:

```sh
sudo bash hardening/install.sh
```

Nenhuma autorização, assinatura, verificação de replay ou evidência foi substituída nesta adaptação. A atualização gerencia código separadamente do estado. Ubuntu 20.04/Python 3.8 continua incompatível; o instalador agora explica o requisito de Python >=3.10 no início.

## Blocos e experiências

Os cinco controles sysctl integrados já declaram Debian 13. A composição de blocos continua no catálogo existente. Escolher um bloco não concede acesso ao broker.

Os experimentos de senhas, SSH, firewall, logs e contas de serviço continuam exclusivos do laboratório. A adaptação de um script de teste NÃO habilita execução dele pelo produto. O firewall experimental ainda depende da topologia NAT QEMU 10.0.2.2; não é um firewall genérico para clientes. O laboratório deve ter cópia recuperável e console.

Quando uma alteração de firewall interrompe a resposta da sessão SSH original, o laboratório usa `lab.remote_trial.RemoteTrial`: agenda a operação localmente, preserva o journal e lê o resultado por uma nova conexão SSH com identidade fixada. O comando de confirmação de restauração do bloco de acesso é `verify-restored`. Esse auxiliar não é um executor de produção e não altera regras para contornar a perda de resposta.

Os nomes históricos `ubuntu_profile_trial.py` e `ubuntu_report_trial.py` foram mantidos para compatibilidade. Eles agora verificam explicitamente ID e versão: Ubuntu 24.04 ou Debian 13, com root. Os journals antigos não foram renomeados. O executor de arquivos cria diretórios ausentes com permissões explícitas, remove diretórios criados que permaneçam vazios na recuperação e preserva arquivos externos. Journals anteriores continuam válidos. O ensaio PostgreSQL descobre versões e clusters instalados; não assume `/etc/postgresql/16/main` e recusa clusters incompletos ou links simbólicos.

## DNSSEC e DoT

```sh
python3 guardian-platform.py --verify-dns
python3 guardian-platform.py --verify-dns --json
```

O diagnóstico usa as verificações estritas existentes: certificado TLS do upstream, resolução positiva autenticada e rejeição de domínio com assinatura inválida. Ele não altera serviços, arquivos ou políticas de DNS. Falha ou ausência de resolver é um bloqueio, não uma aprovação; o comando termina com código 2.

O bootstrap Vagrant original é específico de Ubuntu 22.04/Netplan e permanece intacto. Não o execute no Debian, não troque a configuração de rede por uma cópia de Netplan e não desative DNSSEC/DoT para contornar uma falha. A implantação automática nativa de DNSSEC/DoT no Debian ainda precisa de um adaptador transacional e de qualificação com rede compatível. Rede sem acesso ao upstream TCP/853 não permite homologar esse perfil. A funcionalidade do Guardian sem modificar DNS não equivale a essa homologação.

## Auditorias

USG e Ubuntu Pro são exclusivos do Ubuntu; a preparação retorna `not_applicable` no Debian. Não há comando automático `usg fix`. Lynis mantém o adaptador existente com proveniência Debian. Conteúdo OpenSCAP/CIS deve corresponder ao Debian 13; não reutilize um benchmark Ubuntu como evidência de conformidade Debian.

## Laboratório reutilizável

```sh
python3 lab/isolated_controls.py --distribution debian --artifact CAMINHO_DO_ZIP --wheelhouse CAMINHO_DAS_WHEELS --base-manifest MANIFESTO_QEMU --image-cache CACHE_TEMPORARIO --output RESULTADO_NOVO --scenario combined
```

A matriz aceita a distribuição explicitamente, confere o hash publicado (SHA-256 ou SHA-512), usa identidades privadas por cenário e mantém o executor assinado existente. Os relatórios registram a plataforma e o algoritmo corretos. A exportação de uma matriz completa continua recusando evidências incompletas; não foi reduzida a exigência de homologação.

Mantenha no máximo três VMs de trabalho. Execute rodadas sequenciais, descarte camadas temporárias e preserve base limpa, VM86 e versão atual existentes. Não publique imagens, seeds NoCloud, identidades ou backups privados.

## Evidências desta rodada

Consulte o relatório de adaptação entregue com o pacote. Ele diferencia controles integrados, experimentos de laboratório, regressão Python e limitações do ambiente. Não inferir ganho de índice Lynis, certificação CIS, compatibilidade de aplicações reais ou testes de cada controle isoladamente a partir de um único bloco combinado.
