# Central de eventos pelo terminal — Debian 13

O Controller e o Agent funcionam por SSH, sem navegador, GNOME, GTK ou servidor gráfico. A coleta, assinatura e armazenamento são os mesmos da interface web. Este roteiro acrescenta consultas legíveis no terminal e confirmação de leitura com a conta de operador existente.

## Primeira instalação

Extraia `server-guardian.zip` e entre em `server-guardian`. Confira o SHA256 da entrega. Para preparar o Controller no Debian:

```bash
sudo apt-get update
sudo apt-get install -y python3-venv openssh-client
python3 guardian-install.py --prefix "$HOME/.local/share/sg-controller" install --source "$PWD" --role controller
```

Complete o cadastro de identidades e a confiança SSH pelo [primeiro ciclo funcional](../INICIO-RAPIDO.md). Não inicialize identidades novamente em uma instalação existente. Os comandos abaixo pressupõem um grupo já cadastrado; não existe senha padrão.

## Consultar pelo Controller

Use seus caminhos reais. `GRUPO` e `JOURNAL` precisam ser os mesmos da sua operação; os exemplos usam uma operação chamada `sg-operacao-01`.

```bash
CONTROLLER="$HOME/.local/share/sg-controller/current"
EVENTOS="$CONTROLLER/src/guardian-eventos.py"
PYTHON="$CONTROLLER/venv/bin/python"
JOURNAL="$HOME/.local/state/sg-operacao-01/journal.sqlite"
GRUPO="$HOME/.local/state/sg-operacao-01/group.json"

"$PYTHON" "$EVENTOS" controller-once --journal "$JOURNAL" "$GRUPO"
"$PYTHON" "$EVENTOS" status --journal "$JOURNAL"
"$PYTHON" "$EVENTOS" alerts --journal "$JOURNAL" --alert-state open
"$PYTHON" "$EVENTOS" events --journal "$JOURNAL" --limit 20
```

`controller-once` realiza auditorias assinadas; as consultas `status`, `alerts` e `events` leem as observações já recebidas, sem exigir conexão com o alvo. O resumo diferencia coleta desatualizada, fontes parciais e fontes sem permissão. Nenhum alerta encontrado não significa ausência de invasão.

Filtre uma máquina usando o ID exibido em `status` ou seu nome, quando único:

```bash
"$PYTHON" "$EVENTOS" alerts --journal "$JOURNAL" --machine ID_DA_MAQUINA --severity high
"$PYTHON" "$EVENTOS" events --journal "$JOURNAL" --machine ID_DA_MAQUINA --limit 50
"$PYTHON" "$EVENTOS" status --journal "$JOURNAL" --format json --check
```

O filtro de eventos é aplicado antes do limite. A consulta retorna até 200 registros por execução; o banco mantém a retenção já definida no projeto. Os resumos em texto neutralizam controles de terminal vindos dos dados.

## Confirmar leitura de um alerta

Use o mesmo banco de autenticação do painel, ou cadastre um operador local com a ferramenta existente:

```bash
AUTH="$HOME/.local/state/sg-controller-auth/auth.sqlite"
"$PYTHON" "$CONTROLLER/src/tools/controller_auth.py" --database "$AUTH" add-user operador --role operator
"$PYTHON" "$EVENTOS" ack --journal "$JOURNAL" --auth-db "$AUTH" --user operador --alert ID_COMPLETO_DO_ALERTA
```

A senha é solicitada com entrada protegida. Não a coloque na linha de comando. O comando valida o papel `operator`, registra a ação no mesmo histórico de autenticação e encerra a sessão criada para esse comando. Leitores não podem confirmar. Repetir a confirmação mantém o autor e o horário originais. Confirmar leitura não corrige o problema nem aplica hardening.

Para integração não interativa, existe `--password-stdin`: a senha deve vir de um gerenciador de segredos ou de entrada protegida. Ela nunca é um argumento do comando. A saída pode ser JSON com `--format json`. O usuário do sistema operacional que possui os bancos continua sendo o administrador local; a autenticação da aplicação não protege os arquivos contra esse próprio administrador.

## Saídas e códigos de retorno

As novas consultas usam texto por padrão e aceitam `--format json`. O comando `export` mantém seu JSON anterior para compatibilidade:

```bash
"$PYTHON" "$EVENTOS" export --journal "$JOURNAL" > eventos.json
"$PYTHON" "$EVENTOS" alerts --journal "$JOURNAL" --format json > alertas.json
```

| Código | Significado |
| --- | --- |
| 0 | Comando concluído; não significa que o sistema esteja seguro. |
| 2 | Erro de configuração/operação; em `status --check`, indica pendências. |
| 3 | Autenticação recusada ou papel sem autorização para confirmar. |
| 4 | Alerta não encontrado no escopo solicitado após autenticar. |

`status --check` considera ausência de máquinas, coleta desatualizada, cobertura parcial/indisponível e alertas abertos. Os filtros de listagem não escondem alertas do contador de estado. Sem `--check`, uma consulta concluída retorna zero mesmo que mostre pendências.

## Ativar e automatizar no Agent

Na conta que executa o Agent, indique o mesmo estado usado no comando SSH forçado:

```bash
AGENT="$HOME/guardian/current"
ESTADO="$HOME/.local/state/server-guardian-agent"
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" sensor-enable --state "$ESTADO"
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" timer-install --role sensor --state "$ESTADO"
```

No Controller:

```bash
"$PYTHON" "$EVENTOS" timer-install --role controller --journal "$JOURNAL" "$GRUPO"
systemctl --user status server-guardian-events-controller.timer
journalctl --user -u server-guardian-events-controller.service -n 20 --no-pager
```

Os serviços são de usuário. Para execução após logout e no boot, o administrador pode habilitar `sudo loginctl enable-linger NOME_REAL_DA_CONTA`. Para leitura do journal, pode autorizar a conta do Agent no grupo `systemd-journal`, sabendo que isso amplia o acesso a registros do sistema. Reentre na sessão e reinicie seu gerenciador de usuário para atualizar grupos. O programa não concede essas permissões automaticamente.

Uma sessão SSH mínima pode não disponibilizar o barramento de usuário. Confirme que `systemctl --user` funciona antes de instalar o temporizador. Em caso de erro, consulte o serviço de usuário e o journal; não execute todo o programa como root para contornar o problema.

## Desativar preservando os dados

No Controller:

```bash
"$PYTHON" "$EVENTOS" timer-remove --role controller
```

No Agent:

```bash
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" timer-remove --role sensor
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" sensor-disable --state "$ESTADO"
```

Dados e identidades permanecem. A próxima auditoria não inclui o sensor opcional. Para voltar, habilite o sensor e reinstale os temporizadores. A reversão da versão do código continua sendo a do instalador existente, com estado preservado fora das releases.

## Limites

A retenção continua em 64 eventos no Agent, 10.000 eventos/sete dias e 2.000 alertas/trinta dias no Controller. O journal de auditorias assinadas e as saídas dos temporizadores têm ciclos de armazenamento próprios. Eventos SSH e sudo dependem do que o sistema realmente registra; sudoers pode permanecer ilegível para a conta comum. Não há bloqueio automático de IP, mudança de senha ou edição de firewall por estes comandos.

A qualificação desta entrega deve ser consultada no relatório próprio. Reutilizar uma VM com pacotes GNOME instalados, desligando o alvo gráfico e testando `multi-user.target`, comprova a operação sem sessão gráfica nesse perfil; não equivale a testar uma instalação mínima nova por ISO.
