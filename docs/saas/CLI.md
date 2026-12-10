# Organizações, usuários e permissões pelo CLI

Este guia descreve os comandos de contas e organizações do primeiro bloco SaaS. Na versão 0.4.0-dev.4, consulte também [operações e acompanhamento de máquinas](OPERACOES.md). O serviço não abre portas públicas, não cobra clientes, não envia e-mails e não oferece GUI interativa. Os comandos de contas deste guia não executam hardening. Use Debian 13 com Python 3.10 ou superior; o fluxo também foi exercitado com o Python padrão 3.13.5 do Debian 13 deste ambiente.

O banco SaaS é separado das identidades, journals e bancos do Controller/broker. O hash de senha reutiliza a função scrypt existente do Controller. Não houve substituição de criptografia ou autorização de operações privilegiadas.

## Primeiro ciclo

Na pasta do código, abra um terminal Bash. Não use sudo: o estado será da sua conta local.

```bash
STATE="$HOME/.local/state/server-guardian-saas"
python3 guardian-saas.py --state "$STATE" init --name proprietario
python3 guardian-saas.py --state "$STATE" login --name proprietario
python3 guardian-saas.py --state "$STATE" whoami
python3 guardian-saas.py --state "$STATE" org-create --name "Meu primeiro cliente"
```

Os comandos de senha perguntam a senha sem exibi-la. Não há senha padrão. A senha precisa ter 12–1024 caracteres; não pode ser apenas espaços, nem conter byte nulo ou quebra de linha. `init` é permitido uma única vez e não apaga dados existentes.

Copie o ID da organização exibido. Substitua `ID_ORG` abaixo pelo valor real:

```bash
python3 guardian-saas.py --state "$STATE" user-add --organization ID_ORG --name administrador --role admin
python3 guardian-saas.py --state "$STATE" user-add --organization ID_ORG --name consulta --role reader
python3 guardian-saas.py --state "$STATE" user-list --organization ID_ORG
python3 guardian-saas.py --state "$STATE" org-list
```

Cadastre primeiro um administrador. Para entrar como esse cliente, encerre a sessão anterior e informe a organização:

```bash
python3 guardian-saas.py --state "$STATE" logout
python3 guardian-saas.py --state "$STATE" login --name administrador --organization ID_ORG
python3 guardian-saas.py --state "$STATE" whoami
```

A mesma grafia de usuário pode existir em duas organizações, com contas, senhas e identidades separadas. Informar a organização faz parte do login de cliente. Sem `--organization`, o login é exclusivamente da plataforma.

Para automação, coloque `--json` antes do comando:

```bash
python3 guardian-saas.py --state "$STATE" --json org-list
```

A resposta usa `sg.saas.cli.v1`, com `ok`, `result` ou `error`. Código de saída 0 significa sucesso; 1, erro de operação; 2, argumentos inválidos. Listas usam até 100 itens e retornam `next_after`; informe esse cursor com `--after` para continuar. Senhas automatizadas podem ser fornecidas por stdin usando `--password-stdin`. Nunca passe senhas como argumento do processo ou em exemplos de histórico do shell.

## Permissões

| Ação | Plataforma | Admin do cliente | Operador | Leitor |
|---|---|---|---|---|
| Consultar a própria sessão | Sim | Sim | Sim | Sim |
| Consultar organizações | Todas | Própria | Própria | Própria |
| Criar/suspender/reativar organização | Sim | Não | Não | Não |
| Cadastrar/listar/administrar usuários | Por organização | Própria organização | Não | Não |
| Consultar auditoria administrativa | Global ou por organização | Própria organização | Não | Não |
| Planejar/aplicar controles pelo bloco de operações | Sim | Própria organização | Própria organização | Não |

Operador e leitor terão funções de acompanhamento/operação em blocos futuros. Este bloco não lhes concede administração. Um usuário de cliente pertence a uma única organização nesta primeira versão; não existe acesso compartilhado entre várias organizações para a mesma conta.

O servidor determina o papel a partir do banco em cada comando autenticado. Não há argumento `--actor` ou papel fornecido pelo cliente para contornar essa verificação. IDs inexistentes ou de outra organização retornam o mesmo erro de acesso. O administrador da plataforma permanece separado dos papéis de clientes.

## Operações administrativas

Use os IDs reais mostrados pelo CLI. Todos os comandos abaixo exigem a sessão adequada:

```bash
python3 guardian-saas.py --state "$STATE" org-show --organization ID_ORG
python3 guardian-saas.py --state "$STATE" org-state --organization ID_ORG --status suspended
python3 guardian-saas.py --state "$STATE" org-state --organization ID_ORG --status active
python3 guardian-saas.py --state "$STATE" user-state --organization ID_ORG --user ID_USUARIO --status disabled
python3 guardian-saas.py --state "$STATE" user-state --organization ID_ORG --user ID_USUARIO --status active
python3 guardian-saas.py --state "$STATE" user-role --organization ID_ORG --user ID_USUARIO --role operator
python3 guardian-saas.py --state "$STATE" user-reset-password --organization ID_ORG --user ID_USUARIO
python3 guardian-saas.py --state "$STATE" audit --organization ID_ORG
```

Suspender uma organização revoga suas sessões. Reativar não ressuscita os tokens antigos. Desativar usuário, mudar seu papel ou redefinir sua senha revoga as sessões dele. Não é permitido alterar o próprio acesso administrativo nem remover o último administrador ativo da organização. Cadastre outro administrador antes de substituir o anterior.

A suspensão local de uma conta SaaS não desfaz hardening: este módulo não chama o broker nem acessa as máquinas.

## Sessões, bloqueio e recuperação

Sessões duram 30 minutos. O banco armazena apenas o hash do token. O CLI guarda o token em arquivo privado `STATE/session.token`, sem imprimi-lo. Para simular contas separadas, use `--session-file` antes do comando, apontando para outro arquivo em diretório privado.

Cinco falhas por usuário/organização bloqueiam novas tentativas por cinco minutos. Há também limite global de 50 falhas por janela, para reduzir tentativas distribuídas entre nomes. Essa defesa local não substitui limites por origem, MFA ou proteção de uma futura API pública.

Se aparecer “arquivo de sessão já existe”, execute logout ou escolha outro arquivo. Logout permite remover uma sessão já expirada ou revogada. Arquivo inseguro ou inválido deve ser revisado pelo proprietário local; não publique seu conteúdo.

A recuperação abaixo exige acesso à conta do sistema que é proprietária do banco e confirmação explícita. Não deve ser exposta como endpoint de rede:

```bash
python3 guardian-saas.py --state "$STATE" recover-platform --name proprietario --confirm
python3 guardian-saas.py --state "$STATE" logout
python3 guardian-saas.py --state "$STATE" login --name proprietario
```

Ela redefine a senha da plataforma e revoga **todas** as sessões SaaS. Os usuários precisam entrar novamente. Não altera papéis, organizações ou identidades Ed25519 dos Agents. A redefinição de senha dos clientes é administrativa nesta versão; troca de senha pelo próprio usuário e recuperação por e-mail não foram implementadas.

## Proteção do estado e cópias de segurança

O estado e os arquivos de sessão precisam ficar fora da pasta do código. O diretório deve pertencer à conta do serviço, com modo 0700; banco e tokens, modo 0600. Symlink no diretório final, symlink/hardlink no banco, dono incorreto ou permissões abertas são recusados.

A conta do sistema que possui o banco é uma autoridade local confiável: quem consegue ler/modificar os arquivos do serviço pode contornar a aplicação. Este CLI não cria isolamento contra outros processos dessa mesma conta. Não distribua o banco aos clientes nem conceda shell nessa conta a usuários não confiáveis. Em implantação futura, utilizar conta de serviço própria e API autenticada.

A auditoria registra alterações administrativas e tentativas negadas sem senhas ou tokens. É um journal SQLite local, não uma evidência criptograficamente imutável contra seu proprietário.

A aceitação verificou snapshot consistente usando a API `sqlite3.Connection.backup`, restauração para um diretório privado novo e revogação das sessões restauradas por recuperação local. Não existe ainda comando de backup automático de produção. Não copie um banco em escrita sem procedimento consistente e não sobrescreva o original para experimentar. Após restaurar um backup real, revogue sessões e avalie se credenciais antigas também precisam ser redefinidas. O prazo de 30 dias dos relatórios não autoriza apagar este banco, chaves ou backups.

## Baterias incrementais

O CLI operacional usa somente a biblioteca padrão. Os comandos de teste exigem um ambiente de desenvolvimento com pytest e as dependências de teste do projeto.

```bash
python3 tools/saas_checks.py auth
python3 tools/saas_checks.py tenants
python3 tools/saas_checks.py cli
python3 tools/saas_checks.py persistence
```

Durante a integração, use `python3 tools/saas_checks.py block`. Para conferir também a autenticação existente: `python3 tools/saas_checks.py neighbors`. A regressão total só é acionada explicitamente:

```bash
python3 tools/saas_checks.py full --confirm-full
```

O fluxo funcional, com contas descartáveis e processos reais, exige userland Debian 13:

```bash
python3 lab/saas_cli_acceptance.py --output /tmp/saas-cli-resultado.json
```

As baterias agora usam o executor compartilhado com logs/JUnit em disco e resumo curto. Consulte [a política de contexto e testes](../OTIMIZACAO-CONTEXTO.md).

Ele usa diretórios temporários e não inicializa nem modifica seu estado de uso. Não executa hardening, não inicia VMs e não testa interface gráfica.

## Limite da validação

A evidência deste bloco é do CLI em ambiente Debian 13 com userland/container e processos separados. Não equivale a teste de hardware físico, reboot do seu computador ou implantação SaaS externa. MFA, rede SaaS pública, cobrança, e-mail e GUI continuam fora do bloco de contas. Convites locais, máquinas, acompanhamento e delegação ao Workflow foram acrescentados no bloco de [operações](OPERACOES.md), com limites de validação próprios. A GUI só deve começar após a aprovação do escopo CLI correspondente; nenhuma GUI foi iniciada nesta entrega.

A versão passou a 0.4.0-dev.2 porque o runtime ganhou arquivos. As qualificações de hardening 0.4.0-dev.1 continuam vinculadas à sua fonte antiga; não foram reatribuídas automaticamente ao novo código.
