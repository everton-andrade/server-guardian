# Central de eventos — Debian 13 com interface gráfica

Esta entrega acrescenta observação e revisão de alertas à instalação existente. O painel abre no navegador em `http://127.0.0.1:8766/security`, após entrar no Controller. A interface funciona no GNOME; o Agent também pode rodar sem interface gráfica. As duas funções podem ficar no mesmo computador ou em máquinas distintas já cadastradas pelo canal SSH do projeto.

## O que é observado

- Autenticação SSH recusada: cinco falhas da mesma origem em até cinco minutos geram um alerta. Isso sinaliza uma ocorrência a investigar, não prova uma invasão.
- Alteração dos arquivos `/etc/passwd`, `/etc/group`, `/etc/ssh/sshd_config` e `/etc/sudoers`: compara hash, dono e permissões. Não registra o conteúdo. Arquivos incluídos por outras configurações ainda não são acompanhados.
- Mudança nas contas UID 0 e nos membros explícitos dos grupos `sudo` e `adm`. Regras adicionais de sudoers, LDAP e grupos indiretos não são interpretadas.
- Novo listener TCP em relação à coleta anterior: alerta para revisão, inclusive se for local. UDP e conexões transitórias entre coletas ficam fora desta entrega. São emitidos até 16 eventos de novos listeners por ciclo; acima disso a fonte indica cobertura parcial.
- Sessões administrativas via sudo e recusas de firewall com prefixo `[SG DROP]`: eventos informativos. O projeto não acrescenta regras de firewall nesta etapa.

A primeira coleta cria a referência; não atribui alterações históricas a um ataque. Logs de aplicações web, navegador, extensões, DNS malicioso, arquivos baixados, Suricata e CrowdSec ainda não são fontes integradas.

## Ativar no Agent já instalado

Use a conta que executa o Agent e o mesmo diretório `--state` configurado no comando SSH. Os caminhos abaixo são exemplos para a instalação por usuário; adapte o prefixo se escolheu outro na instalação. Não execute a inicialização das identidades de novo.

```bash
AGENT="$HOME/guardian/current"
ESTADO="$HOME/.local/state/server-guardian-agent"
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" sensor-enable --state "$ESTADO"
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" timer-install --role sensor --state "$ESTADO"
```

A saída mostra a cobertura de cada fonte. Os arquivos sudoers e o journal do sistema podem não estar disponíveis para uma conta comum. A aplicação exibe essa ausência; não exige executar todo o Agent como root. Para permitir a leitura do journal, o administrador pode adicionar **a conta real do Agent** ao grupo `systemd-journal`, após avaliar que isso permite ler outros registros do sistema:

```bash
sudo usermod -aG systemd-journal "$(id -un)"
```

Depois é necessário encerrar a sessão dessa conta e entrar novamente, reiniciando seu gerenciador de serviços de usuário para que os serviços obtenham os novos grupos. Não use `chmod` para tornar logs ou sudoers públicos. A falta de leitura de sudoers continua indicada como indisponível; essa fonte é opcional.

Os temporizadores são serviços **do usuário**. Funcionam durante a sessão; para continuar após logout e iniciar no boot, o administrador pode habilitar a permanência do usuário:

```bash
sudo loginctl enable-linger "$(id -un)"
```

Isso é uma escolha de operação, não uma alteração automática feita pelo instalador.

## Coletar no Controller

O grupo precisa estar cadastrado e com identidades e host SSH fixados. Use o arquivo de grupo e o journal que o seu painel já utiliza. Se Controller e Agent estão juntos, ative ambos os papéis; em máquinas separadas, execute cada comando na máquina correspondente.

```bash
CONTROLLER="$HOME/guardian-controller/current"
GRUPO="$HOME/controller-local-case/operation/group.json"
JOURNAL="$HOME/controller-local-case/operation/journal.sqlite"
"$CONTROLLER/venv/bin/python" "$CONTROLLER/src/guardian-eventos.py" controller-once --journal "$JOURNAL" "$GRUPO"
"$CONTROLLER/venv/bin/python" "$CONTROLLER/src/guardian-eventos.py" timer-install --role controller --journal "$JOURNAL" "$GRUPO"
```

A coleta periódica tenta todas as máquinas dos grupos informados, sem aplicar hardening. A duração depende da quantidade de máquinas e dos timeouts SSH. O serviço tem limite de cinco minutos por execução; grupos grandes exigem dimensionamento posterior. Também é possível coletar manualmente pelo botão **Auditar grupo** no painel.

Abra **Eventos e alertas** na página inicial. Leitores podem consultar e exportar; operadores também podem confirmar leitura de um alerta. Não há bloqueio automático nem envio de mensagens a terceiros. Para acesso remoto, mantenha o túnel SSH do painel; o servidor continua vinculado somente ao loopback.

## Conferir e diagnosticar

```bash
systemctl --user status server-guardian-events-sensor.timer
journalctl --user -u server-guardian-events-sensor.service -n 30 --no-pager
systemctl --user status server-guardian-events-controller.timer
journalctl --user -u server-guardian-events-controller.service -n 30 --no-pager
"$CONTROLLER/venv/bin/python" "$CONTROLLER/src/guardian-eventos.py" export --journal "$JOURNAL" > eventos.json
```

Serviços inexistentes na máquina do outro papel são normais. Falha de coleta, sensor desativado e informações com mais de três minutos aparecem como indisponíveis ou desatualizadas. Uma coleta recente não significa cobertura completa: examine as fontes.

## Retenção, atualização e privacidade

O Agent conserva os últimos 64 eventos em SQLite privado. Envia a janela pelas respostas Ed25519 já existentes, sem abrir uma porta nova. Repetições são deduplicadas no Controller. Se a desconexão exceder a janela, aparece um alerta de lacuna; não existe garantia de entrega ilimitada. A perda do cursor do journal tenta recuperar dez minutos e marca cobertura parcial. A deduplicação local guarda os últimos 512 cursores lidos.

O Controller guarda até 10.000 eventos por sete dias e até 2.000 alertas por trinta dias; a primeira condição atingida remove os mais antigos. A tela mostra os 200 eventos recentes. A fonte do journal lê no máximo 200 registros/1 MiB por ciclo. Em sistemas movimentados, o atraso cresce e deve ser observado. O banco separado tem teto de 16 MiB; o Agent, 4 MiB. A coleta não é um SIEM completo nem substitui backup ou resposta a incidentes.

O Agent guarda resumos permitidos, endereços IP e hashes de arquivos, sem mensagens brutas de log, senhas ou comandos sudo. Os dados ainda podem ser sensíveis: mantenha os diretórios privados e controle o acesso às exportações. As respostas assinadas também continuam no journal de auditoria existente, cuja retenção **não** é modificada por esta entrega. Portanto, os limites do banco de eventos não limitam o espaço de todo o histórico de auditoria.

O estado fica fora das versões instaladas. Os temporizadores criados pelo caminho `current` acompanham a troca de versão; se você os criou apontando para um checkout ou versão fixa, remova e recrie com o caminho desejado. A reinstalação de um temporizador existente é recusada para evitar sobrescrever ajustes do operador.

## Desativar e reverter esta função

No Controller:

```bash
"$CONTROLLER/venv/bin/python" "$CONTROLLER/src/guardian-eventos.py" timer-remove --role controller
```

No Agent:

```bash
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" timer-remove --role sensor
"$AGENT/venv/bin/python" "$AGENT/src/guardian-eventos.py" sensor-disable --state "$ESTADO"
```

Isso interrompe o monitoramento e mantém os dados. O próximo audit não inclui a seção opcional de eventos. Não remove identidades, rollback dos controles ou regras de segurança. Caso tenha habilitado linger exclusivamente para esta função, avalie antes de desativar: outros serviços de usuário podem depender dele.

O coletor não altera configurações do sistema monitorado. A reversão do código continua usando `guardian-install.py --prefix ... rollback`, respeitando o contrato de estado existente. Não restaure um banco antigo para fazer rollback do programa: isso perderia eventos e confirmações recentes.

### Perda de cobertura de arquivo

O Controller gera o alerta **Arquivo monitorado ficou indisponível** quando uma fonte anteriormente legível passa a indisponível no mesmo Agent. O alerta orienta conferir a existência do arquivo e as permissões da conta do Agent. A falta de cobertura na primeira coleta aparece no inventário. Uma indisponibilidade contínua gera um alerta por transição. A nova regra usa as permissões existentes e mantém a decisão sobre restauração com o operador.

O tempo de aviso depende da próxima coleta do sensor e da chegada do lote ao Controller. Com os dois temporizadores padrão de um minuto, as esperas podem se somar. Alterações transitórias inteiramente entre duas amostras podem escapar.

Após ativar o sensor e o temporizador, a ação opcional `watch-enable` de `guardian-eventos.py` instala uma unidade systemd de usuário que chama o sensor quando um dos quatro arquivos monitorados muda. A ação `watch-disable` remove esse acionamento e mantém a coleta periódica. O acesso do Agent ao arquivo e o intervalo de coleta do Controller continuam determinando a cobertura e o prazo até o painel.

O Agent registra a perda de leitura observada no histórico local limitado a 64 eventos. Se o arquivo voltar antes da coleta do Controller, o lote assinado ainda permite emitir o alerta enquanto o registro estiver retido. A cobertura atual pode estar disponível ao mesmo tempo que há um alerta sobre a indisponibilidade anterior.
