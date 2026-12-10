# Treinamento contínuo — 0.4.0-dev.7

O módulo permite preparar uma mensagem educativa ou exercício de resposta, escolher um grupo, revisar e aprovar, acompanhar relatos e aplicar reforço. Há CLI, portal web local e relatórios HTML/JSON. A instalação de Agent não é necessária para o participante.

**Comece pelo laboratório abaixo.** Ele não envia e-mails para funcionários reais nem modifica o hardening. O portal público, a entrega por provedor real e a operação contínua em produção ainda precisam do piloto autorizado.

## Primeiro teste: um comando

Na pasta extraída do programa, abra o terminal e execute como seu usuário normal:

```bash
python3 guardian-training-demo.py --output "$HOME/guardian-treinamento-demo-001" --serve
```

É necessário Python 3 no Linux. O módulo usa a biblioteca padrão; não exige Docker, VM, cadastro externo, sudo ou instalação de um servidor de e-mail.

1. Abra `http://127.0.0.1:8777` no navegador do mesmo PC.
2. Abra o arquivo privado `ACESSO-LOCAL.txt` na pasta criada. Entre como **gestor**, usando a senha aleatória desse arquivo. Não existe senha padrão do produto.
3. Abra **Primeiro exercício**, confira o participante fictício e o texto, e clique em **Aprovar este público e agendamento**.
4. Volte às campanhas e clique em **Entregar nas caixas de teste**.
5. Abra **Caixas de teste** e depois **Abrir exercício**. Faça o reforço e relate a suspeita. Esse ambiente representa o participante; todas as pessoas e endereços são fictícios.
6. Volte à campanha e registre o atendimento do relato. Confira os números e o JSON.

O terminal precisa permanecer aberto. `Ctrl+C` encerra somente o portal e preserva o estado. Se a pasta já existir, o comando se recusa a sobrescrevê-la. Use outro nome para um novo laboratório; não apague o estado para corrigir um erro.

Para reabrir a mesma demonstração, veja `laboratorio.json` e use a conta de manutenção do arquivo privado para fazer login pelo CLI e executar `training-serve`. A senha do proprietário não deve ser compartilhada com participantes. A conta **gestor** é uma conta da organização; a conta **proprietario** administra o estado local.

## Usar no Controller existente

Reutilize sua conta e o estado SaaS já preparados conforme [CLI.md](CLI.md). Exemplo de atalho, executado na pasta do código:

```bash
GUARDIAN_ROOT="$(pwd -P)"
GUARDIAN_STATE="$HOME/.local/state/server-guardian-saas"
sg() { python3 "$GUARDIAN_ROOT/guardian-saas.py" --state "$GUARDIAN_STATE" "$@"; }
sg login --name proprietario
sg org-list
```

Substitua os IDs abaixo pelos resultados reais. Cadastro e aprovação exigem administrador. Leitores consultam somente agregados; operadores podem registrar atendimento de relatos. Senhas são solicitadas pelo terminal, sem argumento de linha de comando.

```bash
sg training-person-add --organization ID_ORG --name "Pessoa de teste" --email pessoa@empresa.test --group piloto --authorized
sg training-create --organization ID_ORG --name "Exercício inicial" --group piloto --base-url http://127.0.0.1:8777 --runs 1
sg training-preview --organization ID_ORG --campaign ID_CAMPANHA
sg training-approve --organization ID_ORG --campaign ID_CAMPANHA --approve HASH_DA_PREVIA
sg training-worker --limit 20
sg training-report --organization ID_ORG --campaign ID_CAMPANHA --export-dir "$HOME/guardian-relatorio-treinamento-001"
sg training-serve --organization ID_ORG --port 8777
```

O hash de aprovação corresponde à prévia real. Se o público mudar antes de aprovar, a aprovação antiga é recusada. O público, o texto e o modo de entrega são congelados ao aprovar. Novos participantes não entram silenciosamente em campanhas já aprovadas.

O modo padrão é **local**. Somente `.test` e `.invalid` são aceitos nesse capturador; as mensagens ficam em `STATE/training-mail/`, com permissões privadas. O visualizador web mostra somente capturas locais do cliente autenticado, nunca mensagens SMTP de produção.

## Periodicidade, pausa e limites

Use `--runs 3 --interval-days 30` ao criar a campanha para três rodadas, separadas por 30 dias. É intervalo fixo, não o primeiro dia de cada mês. `--starts` aceita timestamp UTC; se omitido, começa agora. `--window-days` define a janela de cada rodada, entre um e sete dias.

O worker processa somente campanhas aprovadas, com cliente e aprovador ativos, nos limites técnicos: 100 mensagens aceitas por organização em 24 horas, intervalo mínimo de sete dias por participante e até 50 itens por execução. Campanhas concorrentes podem disputar esse orçamento; o relatório conserva itens adiados ou expirados. O programa não força envio fora da janela.

```bash
sg training-state --organization ID_ORG --campaign ID_CAMPANHA --status paused
sg training-state --organization ID_ORG --campaign ID_CAMPANHA --status approved
sg training-state --organization ID_ORG --campaign ID_CAMPANHA --status cancelled
```

Pausa e cancelamento desativam os links. Mensagens já aceitas ou em envio com resultado incerto não podem ser recolhidas. Expiração e desativação de participante também impedem novas ações pelo link.

### Worker permanente, opcional

Os modelos `provisioning/systemd/guardian-training-worker.service` e `.timer` verificam a fila a cada 15 minutos. **Não foram instalados ou ativados automaticamente.** Os caminhos pressupõem Controller em `$HOME/.local/share/sg-controller` e estado em `$HOME/.local/state/server-guardian-saas`; revise-os antes de usar outro diretório.

Para essa instalação existente, na conta proprietária do estado:

```bash
install -d -m 700 "$HOME/.config/systemd/user"
install -m 600 provisioning/systemd/guardian-training-worker.service provisioning/systemd/guardian-training-worker.timer "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now guardian-training-worker.timer
systemctl --user list-timers guardian-training-worker.timer
```

Para parar: `systemctl --user disable --now guardian-training-worker.timer`. O timer de usuário depende da sessão/linger do sistema; funcionar após logout ou reboot precisa ser verificado no Controller real. O calendário foi conferido, mas esta rodada não homologa o timer em um novo boot de VM. O modelo usa captura local; não o altere para SMTP sem preparar o piloto.

## O que os números significam

Uma visita pode ser um filtro de e-mail. Ela não conta automaticamente como uma falha humana. Uma ação de formulário indica interação explícita, mas não autentica quem estava com o link.

O e-mail orienta a usar o canal de segurança já conhecido da empresa para suspeitas reais. O botão de relato na página mede o exercício após sua abertura; ele não ensina que é necessário clicar numa mensagem suspeita para denunciá-la. Relatos recebidos no e-mail corporativo e botões Gmail/Outlook ainda não são importados automaticamente neste MVP.

O relatório separa mensagens agendadas, aceitas, recusadas, canceladas e incertas; visita não classificada; interação; relato; reforço; atendimento. A taxa de relatos usa mensagens **aceitas** como denominador, não entrega na caixa postal. Não há pixel de abertura, ranking público individual ou nota universal de segurança.

```bash
sg training-acknowledge --organization ID_ORG --job ID_DO_RELATO
sg training-compare --organization ID_ORG --baseline ID_CAMPANHA_ANTERIOR --campaign ID_CAMPANHA_ATUAL --export-dir "$HOME/guardian-comparacao-001"
```

A comparação só calcula deltas se público, modelo, transporte, tipo, janela e rodadas forem equivalentes e não houver perda de dados por exclusão. Comparações com fila ainda aberta são provisórias. Contexto, amostra pequena e diferenças de entrega continuam limitando as conclusões.

## Privacidade e recuperação

Participantes ficam separados de usuários administrativos e máquinas. Cadastre somente pessoas autorizadas no programa. Defina finalidade, papéis, comunicação, base legal e retenção com o cliente; uma caixa de seleção não substitui essa governança.

```bash
sg training-person-state --organization ID_ORG --person ID_PESSOA --status disabled
sg training-forget --organization ID_ORG --person ID_PESSOA --confirm
sg training-purge --organization ID_ORG --confirm
sg training-restore-check
```

`forget` remove os registros da pessoa, suas ações e capturas locais, incluindo temporários associados. `purge` remove campanhas encerradas há pelo menos 90 dias. São exclusões lógicas: cópias exportadas, backups e vestígios forenses não são apagados por esses comandos.

`training-restore-check` exige administrador da plataforma e restaura SQLite, workspaces existentes e capturas locais em cópias temporárias, compara os dados e preserva o original. Tem limites de 64 MiB/1000 capturas; não é um serviço de backup nem restaura provedores ou aplicações externas. Não reenvia mensagens durante o ensaio.

## Preparar o piloto real — etapa pendente

O piloto precisa de organização, domínio HTTPS, remetente/provedor, destinatários autorizados e regras de privacidade reais. Nenhum deles foi cadastrado ou validado por esta implementação. O público e as mensagens precisam ser aprovados pelo cliente. Sem arquivos privados fornecidos, não haverá envio externo.

O adaptador SMTP usa STARTTLS com validação de certificado e autenticação. Ele exige arquivo **0600**, fora do código, com este contrato; os valores abaixo são exemplos não operacionais:

```json
{
  "host": "smtp.provedor.example",
  "port": 587,
  "sender": "treinamento@empresa.example",
  "username": "USUARIO_DO_PROVEDOR",
  "password": "GUARDAR_SOMENTE_NO_ARQUIVO_PRIVADO",
  "approved_recipients": ["participante@empresa.example"],
  "authorization_reference": "Referencia da autorizacao do cliente",
  "domain_checks_reference": "Referencia da conferencia de SPF, DKIM e DMARC",
  "enabled": true
}
```

As referências são declarações do administrador, não verificação automática de domínio ou consentimento. O adaptador não tenta contornar filtros de e-mail nem depende de envio direto do IP residencial.

```bash
sg training-smtp-config-check --smtp-config /CAMINHO/PRIVADO/smtp.json
```

Esse comando verifica formato/permissões, sem conexão ou envio. Ele retorna explicitamente que DNS, entrega e endpoint público não foram comprovados. Para mensagens reais, a campanha precisa ter sido criada e aprovada com `--delivery-mode smtp`, URL HTTPS e público presente na lista autorizada do arquivo. Um worker SMTP não converte campanhas locais em campanhas reais.

### Endpoint dos participantes

O servidor continua vinculado a `127.0.0.1`. `training-serve --public-origin https://DOMINIO_APROVADO` permite o uso atrás de um proxy TLS confiável, preservando o Host aprovado. Nessa origem, somente `/exercise/…` é servido; login, administração, relatórios e caixa local são recusados. O domínio da campanha também precisa corresponder à origem. Cabeçalhos `X-Forwarded-*` não substituem essa configuração.

O proxy/certificado, disponibilidade externa e entrega em caixas reais precisam ser testados no piloto. Não exponha a porta HTTP diretamente. Não há provisionamento automático de domínio, certificado, bounce/webhook, botão Gmail/Outlook, alta disponibilidade ou cobrança automática nesta entrega.

Após a preparação e a autorização específicas, o comando de envio é o mesmo worker com `--smtp-config /CAMINHO/PRIVADO/smtp.json`. **Não o execute com destinatários reais como parte do laboratório.** Uma resposta SMTP aceita não comprova entrega; perda de conexão após submissão fica incerta e não gera nova tentativa automática. Revise o provedor e cancele/replaneje conscientemente, sem editar o banco.

## Validação e manutenção

Use `guardian-test.py --battery training --output DIRETORIO_NOVO` nos incrementos mapeados e a regressão completa antes de empacotar. Os ensaios funcionais estão em `lab/training_cli_acceptance.py`, `lab/training_browser_acceptance.py` e `lab/training_update_acceptance.py`. Playwright/Chromium são dependências de teste, não do aplicativo.

A dev.6 permanece a versão homologada na VM Debian GUI anterior. Os resultados desta dev.7 são de outro runtime e têm escopo local próprio; não herdam automaticamente aquela homologação. Ubuntu continua pausado.
