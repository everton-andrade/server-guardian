# SSH, privilégios, integridade e restauração — 0.4.0-dev.6

Este bloco completa os diagnósticos restantes do quadro de recomendações. Ele não aplica alterações SSH, não concede sudo nem reinicia a máquina. Continua a ordem Debian 13 CLI, validação e depois GUI.

## Primeiro diagnóstico local

Na pasta do projeto:

```bash
python3 guardian-diagnostics.py --output /tmp/guardian-acesso-001
```

Não é necessário cadastro SaaS. O comando produz HTML privado e JSON. A pasta de saída deve ser nova. Sem permissão ou ferramenta, a cobertura é parcial/desconhecida; isso não significa que um controle esteja desativado. O diagnóstico pode ser útil sem SSH instalado em uma estação. Não ative um servidor SSH apenas para preencher um campo.

## Configuração SSH e regras Match

O observador consulta `sshd -t` e `sshd -T`. Retém somente campos permitidos: login de root, senha, keyboard-interactive, chave pública, AuthenticationMethods, PAM e listas Allow/DenyUsers/Groups. Não exporta configuração bruta nem chaves privadas.

Sem contexto explícito, `sshd -T` representa apenas o contexto padrão. Para calcular um cenário de conexão específico, crie um arquivo JSON:

```json
{
  "user": "operador",
  "host": "cliente.exemplo",
  "addr": "192.0.2.10",
  "laddr": "192.0.2.20",
  "lport": 22
}
```

Os endereços acima são exemplos de documentação. Substitua pelos endereços que o servidor realmente verá; NAT e resolução de nome podem afetar o contexto.

```bash
python3 guardian-diagnostics.py --ssh-context /caminho/contexto-ssh.json --output /tmp/guardian-acesso-contexto-001
```

Esse comando usa `sshd -T -C` com campos validados e sem shell. Para a coleta assinada do Agent, um administrador pode provisionar o mesmo JSON em `/etc/server-guardian/ssh-diagnostic-context.json`, como arquivo regular de até 2 KB, pertencente a root e sem escrita por grupo/outros. O produto não cria esse arquivo nem modifica a configuração SSH automaticamente.

A configuração calculada não comprova uma autenticação real, todos os cenários Match ou que o processo sshd em execução usa o mesmo arquivo padrão. Daemons iniciados com caminhos/configurações customizados precisam de validação administrativa própria. Falhas por host keys/permissões permanecem desconhecidas. `PermitRootLogin prohibit-password` ainda permite determinadas formas de login direto de root; ele não equivale a `no`. Keyboard-interactive pode ser necessário para MFA: o alerta pede revisão, não desativação automática.

## Sudo e contas locais

O inventário lê contas/grupos locais, identifica UID zero e associação a sudo/wheel inclusive por grupo primário. Em seguida tenta `sudo -n -l -U CONTA`, sem solicitar senha e sem executar os comandos listados. A sintaxe de sudoers é consultada por `visudo -c`.

Só são exportados o resultado da consulta e indicadores de tags observadas, como NOPASSWD ou uma regra ampla ALL. A lista bruta de comandos, argumentos e variáveis não é armazenada no relatório. Esses indicadores não são um interpretador completo de sudoers: tags, negações, LDAP/SSSD e contas externas precisam de avaliação própria.

Há limite de 16 contas apresentadas/consultadas e prazo agregado. Falta de privilégio para consultar outra conta não é tratada como ausência de sudo. Grupos administrativos não representam, sozinhos, todos os privilégios efetivos.

## Nova sessão do Agent antes de mudanças

No Controller autenticado:

```bash
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" machine-access-check --organization ID_ORG --machine ID_MAQUINA
```

O comando usa host key e identidades fixadas, desabilita multiplexação SSH para esta consulta e verifica a resposta/evidência assinada pelo contrato existente. Registra a confirmação separadamente, sem renovar a data da última auditoria completa. Operadores/administradores podem executar; o escopo da organização é obrigatório.

**Uma sessão do Agent não é uma segunda sessão administrativa.** O resultado mantém `administrative_session_verified=false`, `alternate_access_verified=false` e `authorizes_ssh_change=false`. Não comprova sudo nem console.

Antes de qualquer mudança SSH real, o operador precisa conferir acesso alternativo, manter a sessão atual aberta, testar uma nova sessão administrativa, validar a nova configuração, ter backup/recuperação e repetir o teste após aplicar. Este bloco não adiciona controle de alteração SSH ao broker e não libera mudanças a partir de um checkbox ou declaração manual.

## Arquivos críticos e mudanças

A verificação examina dono, grupo, modo e hashes limitados de passwd, group, sudoers, configuração SSH e entradas de sudoers.d, sshd_config.d e pam.d. Shadow/gshadow têm somente metadados: seu conteúdo não é lido ou hasheado. Symlinks não são seguidos. Arquivos que mudem durante a leitura, excedam limites ou estejam inacessíveis ficam parciais.

A referência é uma baseline Debian de dono root e modos máximos; não é uma certificação completa. ACLs, capacidades, caminhos ancestrais e todos os arquivos do sistema não são auditados. Um hash diferente indica mudança, não legitimidade nem invasão.

Novas observações acompanham separadamente alterações na configuração SSH calculada, contas/grupos e arquivos críticos. A referência existente só muda mediante aprovação administrativa da observação mais recente. Mudança de boot, isoladamente, não é tratada como alteração de conta ou arquivo. Ao atualizar um Agent antigo, diferenças de cobertura podem aparecer na primeira comparação; revise antes de aprovar uma nova referência.

## Logs através de reboot

O diagnóstico consulta a configuração efetiva apresentada por `systemd-analyze cat-config systemd/journald.conf` e os boots visíveis em `journalctl --list-boots`. Não lê mensagens brutas de log neste bloco.

Os resultados são separados:

- Storage=persistent é intenção de configuração, não prova de reboot.
- Logs de boot anterior visíveis são evidência de retenção observada, sem garantir completude ou um novo ensaio.
- Sem permissão ou sem boot anterior visível, não se presume perda nem persistência comprovada.

Um teste real exige registrar boot ID, reiniciar administrativamente, conferir novo boot e verificar os registros. Nenhuma VM ou máquina foi reiniciada por esta implementação.

## Teste real de restauração do estado do Controller

Autenticado como administrador da **plataforma**, execute no Controller:

```bash
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" controller-restore-check
```

O ensaio faz snapshot consistente pela API de backup SQLite, restaura em outro banco temporário, verifica integridade/referências, compara dados e consulta a conta no estado restaurado. Também copia e compara os arquivos de `operations/`, sob locks das operações suportadas pelo CLI. O original não é sobrescrito. As cópias temporárias são privadas e removidas ao final; este comando não cria um backup permanente.

Operações em execução ou dispatch incerto bloqueiam o ensaio. Links são recusados. O limite é 64 MiB e 1024 arquivos, com prazo de processamento. Pare ferramentas externas que escrevam diretamente nos workspaces: elas não obedecem necessariamente aos locks do SaaS.

O escopo é **SQLite SaaS e workspaces locais**. Não inclui identidades referenciadas fora desse diretório, bancos de aplicações, arquivos dos clientes, backups remotos dos Agents nem funcionamento de APIs após recuperação. O exemplo PostgreSQL existente em `lab/reference_api/backup_restore.sh` continua específico do laboratório, não um restaurador genérico de clientes. Uma restauração real para produção também exige o procedimento de revogação de sessões e revisão de credenciais já documentado.

## Relatórios, segurança e limites

Os campos entram no inventário assinado existente, no painel HTML/JSON e no relatório mensal. A sessão nova e o ensaio de restauração ficam no histórico administrativo. Os coletores não reimplementam autorização, Ed25519, replay, broker ou rollback.

Para manter o limite do envelope, listas podem ter apresentação limitada. Se eventos do sensor precisarem ser reduzidos no transporte, o inventário informa omissões, quantidade original e hash; o estado do sensor não é apagado. Cobertura parcial não deve ser interpretada como ausência de incidentes.

A validação local inclui fixtures de contexto SSH/cgroups/journal, falhas, isolamento de clientes e restauração SQLite real em cópia isolada. Ela não é homologação de duas máquinas por SSH real, broker root, reboot ou recuperação de aplicações do cliente. Depois de homologar o bloco no Debian 13 CLI, seguir para Debian GUI.
