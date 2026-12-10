# Acompanhar uma manutenção por grupo

Instale o módulo 00 atualizado no Controller e nos Agents conforme o laboratório SSH do README. O executável usado no destino é o mesmo do transporte SG00. Entre na raiz do projeto no Controller e ative o ambiente Python do módulo 00.

Cada grupo tem um arquivo de configuração e uma lista de destinos do orquestrador. Cada destino do registro v1 tem name, server_id, ssh_config, known_hosts, controller_state e agent_public. Use caminhos absolutos para esses arquivos e a identidade Agent fixada no cadastro. Guarde o journal em diretório privado exclusivo do operador.

Exemplo de grupo em grupo.json, ao lado de destinos.json:

```json
{
  "name": "producao",
  "registry": "destinos.json",
  "checks": [
    {"name":"API","type":"http","target":"https://api.exemplo.com/health"},
    {"name":"DNS","type":"dns","target":"api.exemplo.com"},
    {"name":"Certificado","type":"tls","target":"api.exemplo.com","port":443},
    {"name":"Banco local","type":"sqlite","target":"/srv/app/dados.sqlite"}
  ]
}
```

Configure os endereços e o caminho do banco para o seu ambiente. Os testes de serviço partem do Controller. HTTP verifica o status final 2xx, TLS valida o certificado e nome, DNS consulta o resolvedor do sistema e SQLite abre um arquivo local existente em modo de leitura e consulta sua integridade.

```bash
export PYTHONPATH="tools:sg-module00-controller-agent-v0.1"
DB="$HOME/.local/state/server-guardian/frota/journal.sqlite"
python3 tools/fleet.py collect grupo.json --journal "$DB" --phase before
# Execute a manutenção.
python3 tools/fleet.py collect grupo.json --journal "$DB" --phase after
python3 tools/fleet.py report grupo.json --journal "$DB" > manutencao.json
```

Cada coleta grava resultados mesmo quando algum destino fica pendente. Código de saída 2 indica falha de coleta ou de verificação. O relatório mostra o histórico das identidades atualmente cadastradas no grupo, o último contato com auditoria verificada, a versão informada pelo Agent, diferenças desde a última coleta bem-sucedida e as rodadas do grupo. Uma tentativa malsucedida ou uma auditoria com mais de 24 horas classifica a máquina como pendente. Ajuste o prazo com --stale-hours. A primeira observação forma a referência.

Um Agent atualizado coleta versões de pacotes Debian instalados, serviços systemd em execução e portas TCP/UDP em escuta, além do kernel. A cobertura de cada seção aparece no evento. Se a lista exceder o espaço reservado na resposta assinada, a comparação usa a soma SHA-256 da lista. Agents antigos continuam fornecendo inventário básico.

Para anexar uma recuperação, inclua em recoveries um objeto com machine (nome do destino), broker_pin (arquivo público confiável daquele broker) e receipt (recibo assinado do rollback). Os caminhos são relativos ao arquivo de grupo. A importação verifica as assinaturas do Controller e do broker antes de exportar. O operador associa o pin do broker à identidade Agent correspondente no cadastro local.

## Exportar para leitura e automação

Na raiz do pacote, com o ambiente do Controller ativo, exporte o journal já coletado para uma nova pasta.

```bash
PYTHONPATH=tools:sg-module00-controller-agent-v0.1 python3 tools/fleet.py report grupo.json --journal "$DB" --export-dir relatorio-manutencao > /dev/null
```

Abra manutencao.html no navegador. Use a impressão do navegador para salvar em PDF. manutencao.json contém schema_version 1, o mesmo report_id do HTML, horários UTC, histórico e recibos assinados incluídos. O campo status de cada verificação usa passed, failed ou no_result. Uma verificação atualmente configurada e ausente de uma rodada histórica recebe no_result. Para conservar a identidade do grupo ao renomeá-lo, defina group_id no arquivo de configuração. Por padrão o identificador deriva do nome do grupo.

## Painel do Controller

Na raiz do pacote, ative o ambiente Python do módulo 00 e use o mesmo grupo e journal da CLI.

```bash
export PYTHONPATH=tools:sg-module00-controller-agent-v0.1
python3 tools/fleet_dashboard.py grupo.json --journal "$DB" --auth-db "$AUTH"
```

Abra http://127.0.0.1:8766 no Controller. Para usar outro computador, execute nele `ssh -N -L 8766:127.0.0.1:8766 usuario@controller` e abra o mesmo endereço no navegador. Crie os usuários conforme a seção de login antes de iniciar o painel. As permissões de consulta e operação são verificadas no servidor. Para exibir vários grupos, passe seus arquivos separados por espaço antes de --journal.

Expanda o nome de uma VM para ver a auditoria e a versão do Agent. Use Atualizar estado durante a execução para consultar fila e progresso. Coletar antes e Coletar depois alimentam a comparação das verificações. Auditar pendentes tenta novamente as máquinas com coleta vencida ou sem confirmação. A CLI oferece a mesma operação em `fleet.py retry`. Cada grupo dispõe de relatório HTML e JSON.

O journal vincula a configuração pelo caminho do arquivo a um ID estável. Edite name no mesmo arquivo para renomear. Se dois grupos antigos já gravavam rodadas sob um único nome, os dados antigos só permitem recuperar esse conjunto agregado. Na migração ele recebe o ID histórico derivado do nome. Cadastre primeiro o arquivo correspondente ao histórico, usando o ID derivado ou sem group_id. Para históricos novos, arquivos diferentes podem ter nomes de exibição iguais. Preserve o caminho da configuração ao atualizar.

## Cadastrar uma VM

Prepare a conta SSH, a identidade Agent, a autorização do Controller e a chave de host fixada conforme o provisionamento do módulo 00. O assistente cadastra uma VM já provisionada no grupo escolhido:

```bash
python3 tools/fleet_enroll.py grupo.json
```

Informe os caminhos locais solicitados. O cadastro só é salvo depois da verificação dos arquivos e de uma auditoria assinada pelo Agent. O registro de destinos pode ser criado no primeiro cadastro.

Em uma VM comum, instale o módulo 00 em um ambiente Python e disponibilize o comando sg-audit-agent no PATH da conta SSH. Por exemplo, usando um ambiente virtual gerenciado pelo administrador:

```bash
sudo apt-get install -y python3-venv
sudo python3 -m venv /opt/sg-audit
sudo /opt/sg-audit/bin/pip install ./sg-module00-controller-agent-v0.1
sudo ln -sfn /opt/sg-audit/bin/sg-audit-agent /usr/local/bin/sg-audit-agent
```

O Agent usa ~/.local/state/server-guardian-agent da conta SSH. Instalações do laboratório Vagrant seguem com suporte ao executável anterior.

## Login e permissões do painel

O painel exige autenticação. Na conta local que opera o Controller, escolha uma pasta privada para guardar usuários, sessões e o registro de operações. Crie pelo terminal um usuário de operação e, se necessário, outro de consulta.

```bash
export PYTHONPATH=tools:sg-module00-controller-agent-v0.1
AUTH="$HOME/.local/state/server-guardian-auth/auth.sqlite3"
python3 tools/controller_auth.py --database "$AUTH" add-user operador --role operator
python3 tools/controller_auth.py --database "$AUTH" add-user consulta --role reader
python3 tools/fleet_dashboard.py grupo.json --journal "$DB" --auth-db "$AUTH"
```

O comando pede a senha sem exibi-la. Guarde uma senha de pelo menos 12 caracteres. O perfil reader pode consultar e exportar relatórios. O perfil operator também inicia auditorias. O botão Sair revoga a sessão. O prazo padrão é de 30 minutos a partir do login, ajustável por --session-minutes, entre 1 e 1440.

Para consultar as operações por usuário:

```bash
python3 tools/controller_auth.py --database "$AUTH" events
```

O registro contém solicitações de auditoria, resultados, acessos negados, login e logout. Cinco senhas erradas consecutivas bloqueiam aquele nome por cinco minutos. As sessões ficam armazenadas por hash. O transporte do painel continua limitado ao endereço local. Para acesso remoto, use o túnel SSH descrito acima. O canal local usa HTTP e deve permanecer restrito a loopback e ao túnel.
