# Execução de controles declarativos

Os cinco controles 1.1.0 possuem execução persistente e verificação após reboot. Consulte [PERSISTENCIA.md](PERSISTENCIA.md) para o ciclo de aprovação, reinicialização e recuperação. As descrições antigas de runtime abaixo se referem às versões 1.0.0; para as versões persistentes, o guia novo rege o ciclo de reboot.

O catálogo executável usa o contrato de metadados SG00 e adiciona versão, parâmetro, valor, edição e compatibilidade. O broker partilha a identidade e a autorização já inscritas para hardlinks.

Esta versão inclui os controles de hardlinks, dmesg, endereços do kernel, FIFOs e dumps de processos privilegiados. Os três últimos foram entregues como contribuições JSON usando o executor comum. Consulte o [caso de contribuição e medição](CONTRIBUICOES.md) antes de escolher os ajustes: as dependências de depuração, coleta de dumps e IPC precisam de revisão por aplicação. A aprovação continua sendo feita por controle e grupo; a medição conjunta do laboratório não cria uma operação de produção atômica entre vários controles.

## Instalação e inscrição

Na raiz extraída, após instalar python3 e python3-cryptography, rode:

```bash
sudo bash hardening/install.sh
sg-controls catalog
sudo /opt/server-guardian-hardlinks/sg-controls enroll /caminho/controller/identity.json
```

O instalador mantém o estado anterior e instala sg-controls junto com sg-hardlinks. A inscrição preserva a identidade existente. No SSH dedicado, acrescente com visudo a permissão exata de executar /opt/server-guardian-hardlinks/sg-controls broker. O comando recover é uma operação do administrador local.

## Preparar o ambiente do Controller

Na raiz do projeto, crie uma vez o ambiente Python usado pela CLI e pelo painel.

```bash
sudo apt-get install -y python3-venv
python3 -m venv .controller-venv
.controller-venv/bin/pip install ./sg-module00-controller-agent-v0.1 rich
source .controller-venv/bin/activate
export PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1
```

Nas próximas sessões, ative esse mesmo ambiente. Cadastre os Agents e suas chaves de host conforme hardening/FROTA.md. O laboratório desta conversa já está preparado.

## Configurar o grupo

No arquivo de grupo já utilizado pelas auditorias, acrescente hardening. O broker_pin deve vir do servidor pelo canal de inscrição confiável. controller_state aponta para a identidade privada autorizada nesse broker, que pode ser a mesma da auditoria ou uma identidade operacional dedicada.

```json
{
  "name":"aplicacoes",
  "registry":"destinos.json",
  "sample_size":1,
  "checks":[{"name":"API","type":"http","target":"https://api.exemplo.com/health"}],
  "hardening":{
    "api-01":{"broker_pin":"api-01-broker.json","controller_state":"/caminho/controller"},
    "api-02":{"broker_pin":"api-02-broker.json","controller_state":"/caminho/controller"}
  }
}
```

A primeira VM do registro é a piloto. O plano conserva a ordem aprovada. As verificações de serviço são executadas no Controller. Uma verificação que já falha antes da mudança pausa o lote antes da aplicação. A perda da comunicação autenticada com o Agent também pausa a operação.

## Planejar, aprovar e conferir

```bash
export PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1
export DB="$PWD/controller-journal.sqlite3"
python3 tools/controls_cli.py plan grupo.json SG-03-DMESG --journal "$DB" --output plano.json
python3 tools/controls_cli.py execute grupo.json plano.json --journal "$DB" --confirm
python3 tools/controls_cli.py reconcile grupo.json ID_DO_LOTE --journal "$DB"
python3 tools/fleet.py report grupo.json --journal "$DB" --export-dir relatorio-novo
python3 tools/fleet.py sample grupo.json --journal "$DB"
```

O plano inclui os recibos iniciais, as versões, o hash das declarações, os destinos e a configuração das verificações. Cada pedido assinado vincula esse plano ao controle e ao valor inicial observado. A aplicação exige o valor inicial aprovado. Se o sistema mudou, gere outro plano após inspecionar.

Antes de uma aplicação, o Controller faz uma nova leitura assinada. Se o valor divergir do plano, pausa o lote antes de solicitar a mudança, preserva as demais VMs na fila e registra o motivo para revisão. A comparação no broker continua ativa para recusar mudanças ocorridas entre essa leitura e a escrita. Não force um valor sobre uma alteração feita por outra ferramenta; revise quem administra o parâmetro e gere um novo plano.

A piloto passa por aplicação, leitura posterior, comunicação com o Agent e verificações de serviço. Depois o Controller avança uma VM por vez. Uma falha pausa o lote e solicita rollback da VM afetada. Nas versões persistentes, cada aplicação fica pending_reboot e só libera a próxima VM depois da reconciliação após reboot. O journal registra queued, applying, verified, recovering, restored, precheck_failed ou manual_intervention. Uma execução interrompida entra em pending_reconciliation na retomada. A mesma aprovação não reabre um lote concluído.

## Recuperação local e atualizações

Com acesso ao console da VM, um administrador pode executar:

```bash
sudo /opt/server-guardian-hardlinks/sg-controls recover ID_DA_TRANSACAO --confirm
# Para uma transação criada pelo antigo sg-hardlinks:
sudo /opt/server-guardian-hardlinks/sg-controls recover ID_DA_TRANSACAO --legacy --confirm
```

O broker usa o backup e a declaração guardados no journal, verifica o boot e assina um recibo de recuperação local. A ação fica disponível mesmo com o Controller fora do ar. Depois use reconcile no Controller para obter essa evidência e atualizar o lote. Nas transações antigas de runtime, a restauração de um boot anterior é recusada. No escopo persistente, a configuração pode ser recuperada após outro boot, com reboot adicional e conferência; o valor antigo de runtime não é escrito às cegas. Uma alteração externa que difere do valor aprovado e do backup exige inspeção administrativa.

O banco anterior de hardlinks continua presente. Os dois caminhos respeitam o mesmo lock e recusam uma aplicação concorrente no mesmo recurso. A reversão usa a declaração da transação mesmo após a atualização do catálogo.

## Edições e licença

Os dois controles iniciais são gratuitos e podem ser usados em várias VMs. Controles com editions igual a paid consultam o adaptador SG08 existente. O Controller exige commercial no grupo, apontando para um JSON contendo license, activation, revocation, trusted_keys (chaves públicas em base64), installation_id e assigned_servers. O broker exige o mesmo conjunto em /var/lib/server-guardian-hardlinks/commercial.json, sob controle de root, com sua identidade entre as vagas atribuídas.

O adaptador valida assinatura, ativação, prazo, revogação e limite de vagas. A execução comercial requer Pydantic 2 no Python que executa o broker e as dependências SG08. Em Debian 13 e Ubuntu 24.04, instale python3-pydantic pelo gerenciador de pacotes. Em Ubuntu 22.04 o pacote da distribuição pode ser anterior à versão 2, e o runtime comercial exige provisionamento compatível pelo administrador. Os controles gratuitos e a recuperação usam python3-cryptography.

## Integridade da distribuição

O checksum do ZIP identifica a revisão distribuída. Para releases oficiais assinadas, gere uma identidade de publicação dedicada fora do repositório com tools/artifact_sign.py init e guarde identity.json como pin público por um canal confiável.

```bash
python3 tools/artifact_sign.py verify server-guardian.zip --signature server-guardian.signature.json --public chave-publica-confiavel.json
```

A chave privada de publicação pertence ao mantenedor. O workflow de release exige o segredo SG_RELEASE_IDENTITY_JSON e o segredo SG_RELEASE_PRIVATE_KEY_B64 para gerar a atestação antes de publicar. Configure também as regras de revisão e proteção de tags no GitHub. O laboratório usa uma identidade sintética para testar assinatura e adulteração.

## Agendamento de amostras

O agendador conserva a próxima execução no journal. A seleção gira de acordo com sample_size do grupo, com padrão de uma máquina por rodada.

```bash
python3 tools/fleet_scheduler.py grupo.json outro-grupo.json --journal "$DB" --interval 3600
```

Use --once para executar apenas o que estiver vencido. O processo pode ser supervisionado pelo serviço de inicialização do cliente usando a mesma conta do Controller. Após uma interrupção, as execuções planejadas ou sem confirmação continuam visíveis no journal. O próximo horário evita disparos duplicados de agendadores concorrentes.

Os subcomandos de planejamento e lote usam também as dependências do Controller (incluindo Pydantic 2). Execute-os no ambiente virtual do Controller, como nos exemplos de python3 tools/controls_cli.py. O broker, o catálogo gratuito, as operações assinadas individuais e a recuperação local continuam usando o Python do sistema com cryptography.

Para separar as credenciais SSH de auditoria e de operação, configure também ssh_config e known_hosts em cada entrada de hardening. Esses arquivos serão usados apenas pelo transporte do broker. O teste de conectividade do Agent continua usando o cadastro de auditoria. Uma chave com forced command deve apontar para seu respectivo comando, sg-audit-agent ou o broker operacional.

Os subcomandos execute e reconcile imprimem o resultado estruturado e retornam código 2 quando o lote permanece pausado ou requer conferência. O código 0 de execute corresponde ao lote concluído. O campo detail inclui verificações e recibos por máquina.

Quando o valor já está conforme, o plano registra observe. A execução confirma o valor e os serviços, sem criar uma nova propriedade de backup para esse recurso. Uma falha de serviço nesse caminho pausa o lote com service_failed_no_change. A mudança anterior conserva sua própria transação e sua estratégia de recuperação.
