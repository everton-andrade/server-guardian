# Acesso e integridade — 0.4.0-dev.6

Implementados os blocos restantes de diagnóstico SSH/privilégios e integridade/rastreabilidade. Nenhuma configuração SSH, sudoers, autorização do broker ou política do sistema foi alterada. Não houve VM ou reboot.

## Resultado observado

- **1.878 testes passaram, 0 falhas e 3 skips**, em 32,785 s no executor Python 3.12.
- **25 testes novos**, incluídos na regressão, cobrem contexto SSH, entrada inválida, grupos primários, listagens sudo filtradas, arquivos críticos, symlinks, hashes, boots do journal, isolamento, conexão nova e restauração real do estado em cópia isolada.
- Contas: **12 verificações em 37 comandos reais**, Python 3.13.5 em Debian 13 userland.
- Operações: **13 verificações em 29 comandos CLI**, incluindo novo teste de acesso do Agent, ensaio SQLite/workspaces e bloqueio de cliente sem papel de plataforma. Dois Agents locais em processos separados verificam assinaturas existentes; a ponte local de subprocessos substitui SSH neste laboratório.
- Diagnóstico local no Python padrão gerou HTML/JSON sem cadastro ou elevação. Dados SSH/sudo/journal indisponíveis permaneceram parciais; isso não foi convertido em aprovação.

As aceitações funcionais correspondem ao mesmo runtime final. Os três skips conhecidos são dois módulos de coleção da API de laboratório sem psycopg/fastapi e um teste de procfs sem a propriedade root exigida. Skips de coleção podem representar vários casos não executados. A suíte verde não é homologação física.

## Entregas e limites

| Entrega | Comportamento |
|---|---|
| SSH | sshd -t e configuração calculada -T; contexto validado -C explícito quando fornecido. Sem contexto, não se presume avaliação de Match. Campos permitidos, sem chaves ou configuração bruta. |
| Privilégios | Contas/grupos locais, UID zero, grupo primário sudo/wheel e consultas sudo -n -l -U limitadas. Tags são observações, não interpretação completa de sudoers ou LDAP. Sem senha, execução de comandos listados ou elevação automática. |
| Nova sessão | Consulta assinada com multiplexação desligada; evidência e registro próprios. Preserva host key pinning e verificadores existentes. Não afirma acesso administrativo/console e não autoriza mudar SSH. |
| Integridade | Dono, grupo, modo e hashes de arquivos selecionados. Shadow/gshadow somente metadados; symlinks não seguidos. Mudanças de arquivos, contas e SSH entram na comparação com referência aprovada. |
| Logs | Configuração de journald e boots visíveis são fatos separados. Histórico visível não é um novo ensaio de reboot nem garantia de logs completos. |
| Restauração | Snapshot SQLite real, restauração temporária, integridade/FKs, comparação de dados, leitura da conta restaurada e cópia/comparação de operations/. Original preservado; cópias removidas. Somente administrador da plataforma. |

O ensaio de restauração tem limite de 64 MiB/1024 arquivos e não inclui chaves/identidades externas, bancos de aplicações, arquivos dos clientes nem backups dos Agents. Tools externos que escrevam diretamente nos workspaces devem estar parados. Operações em execução ou dispatch incerto bloqueiam o ensaio. Tests injetaram cópia corrompida e confirmaram recusa sem sobrescrever o original.

## Segurança e orçamento

Criptografia, replay, broker, evidências e rollback existentes foram preservados. O teste de nova sessão usa os verificadores reais do protocolo com transporte em fixture. O limite do envelope assinado permanece: se detalhes de eventos forem reduzidos no transporte, omissão/quantidade/hash são marcados e o estado do sensor não é apagado. Cobertura parcial não prova ausência de incidentes.

## Uso

```bash
python3 guardian-diagnostics.py --output /tmp/guardian-acesso-001
python3 guardian-saas.py --state DIRETORIO_PRIVADO machine-access-check --organization ID_ORG --machine ID_MAQUINA
python3 guardian-saas.py --state DIRETORIO_PRIVADO controller-restore-check
```

Os dois últimos comandos exigem login; o último exige papel de plataforma. Veja [o guia completo](../../saas/ACESSO-INTEGRIDADE.md) para contexto SSH, interpretação e limites. Dados reais de contas e arquivos desta máquina não foram publicados no resumo.

## Próxima homologação

No Debian 13 CLI iniciado normalmente: verificar leituras com o nível real de acesso, contexto Match do cliente, segunda sessão administrativa e console; executar ensaio de reboot/logs e restauração de aplicações em destino isolado. Este bloco não implementa aplicação SSH no broker. Após homologar CLI, seguir para Debian GUI. Não declarar esta versão homologada em máquinas reais com base nos testes locais.
