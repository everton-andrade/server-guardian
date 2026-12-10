# Acompanhar máquinas e aplicar melhorias pelo Controller

Este bloco é da versão **0.4.0-dev.4**, com foco no Debian 13 CLI. Ele acrescenta cadastro com convite, saúde da frota, mudanças desde uma referência, observação de atualizações, operações por grupos, relatório mensal e recuperação guiada.

O painel é um **arquivo HTML privado**, atualizado quando você exporta novamente. Não é um site SaaS público nem uma interface gráfica interativa. Ainda não há cobrança automática, portal externo ou instalador de Agent com confiança inicial automática.

## Onde executar

Execute estes comandos **no Controller**, dentro da pasta do projeto. O Agent precisa estar instalado e autorizado pelo procedimento existente de [primeiro ciclo de frota](../PRIMEIRO-CICLO-FROTA.md). O provisionamento inicial das chaves e a conferência da identidade exigem um administrador; o convite não substitui essa conferência.

Use um ambiente Python com as dependências do Controller instaladas. Administração de contas isoladamente usa a biblioteca padrão; coleta e operação remota também precisam das dependências existentes de SG00 e OpenSSH. Não execute o SaaS com sudo nem use o banco como arquivo compartilhado entre clientes.

Depois de preparar a conta conforme [CLI.md](CLI.md), este atalho reduz os comandos:

```bash
GUARDIAN_ROOT="$(pwd -P)"
GUARDIAN_STATE="$HOME/.local/state/server-guardian-saas"
sg() { python3 "$GUARDIAN_ROOT/guardian-saas.py" --state "$GUARDIAN_STATE" "$@"; }
sg login --name proprietario
sg org-list
```

Use o mesmo Python do ambiente de desenvolvimento/instalação preparado. Substitua `ID_ORG`, `ID_MAQUINA` e `ID_OPERACAO` pelos IDs reais mostrados pelo programa. Não há usuário ou senha padrão.

## 1. Cadastrar uma máquina

O administrador prepara um arquivo de conexão, com **caminhos absolutos do Controller** para arquivos previamente verificados:

```json
{
  "ssh_config": "/caminho/privado/maquina.ssh",
  "known_hosts": "/caminho/privado/known_hosts",
  "controller_state": "/caminho/privado/identidade-controller",
  "agent_public": "/caminho/privado/agent-public.json",
  "broker_pin": "/caminho/privado/broker-public.json",
  "checks": []
}
```

`ssh_config` precisa conter `Host default`. O acesso usa chaves, host key fixada e BatchMode: não vai pedir senha SSH nem aceitar automaticamente uma chave desconhecida. `broker_pin` é opcional para apenas acompanhar; é obrigatório para aplicar hardening. `checks` aceita as verificações existentes HTTP, JSON autenticado, TLS, DNS e SQLite. Configure verificações da aplicação antes de alterar uma máquina com API ou banco importante. Sem checks específicos, a saúde dessas aplicações não foi comprovada.

Não coloque senhas/tokens no arquivo de conexão. Para JSON autenticado, use o `headers_file` privado previsto no contrato de application_probe, com caminho absoluto. A conta do sistema que possui estes arquivos é confiável; não dê shell nessa conta a clientes não confiáveis.

```bash
sg machine-invite --organization ID_ORG --name "Servidor principal" --connection /caminho/conexao.json --invite-file "$GUARDIAN_STATE/convite-principal"
sg machine-enroll --invite-file "$GUARDIAN_STATE/convite-principal" --group piloto
sg machine-list --organization ID_ORG
```

O segundo comando é o comando curto de cadastro, **executado no Controller autenticado**. Não é um comando para colar em um Agent externo sem preparação. O convite dura 15 minutos, é de uso único e fica em arquivo 0600; o banco guarda somente seu hash. TTL configurável de 60 a 3600 segundos. A mesma identidade de Agent não pode pertencer a dois clientes.

A tentativa de cadastro faz uma auditoria assinada real antes de salvar. Falha de conexão ou autorização não consome o convite. Se as identidades, known_hosts ou configuração SSH mudarem depois, as operações param para revisão. Não remova a fixação de confiança para fazê-las funcionar.

### Agent com comando SSH fixo

Se a chave SSH usa `restrict,command="..."`, o servidor executa somente o lançador fixado. O `export SG_FLEET_INVENTORY=1` enviado pelo Controller não é executado nesse caso. Um Agent atualizado pode, portanto, continuar retornando apenas distribuição e kernel.

O administrador deve habilitar `SG_FLEET_INVENTORY=1` **no lançador existente do Agent**, antes do `exec` que já foi autorizado, mantendo o mesmo ambiente Python e diretório de estado. Preserve a cópia anterior, as chaves, `restrict`, a identidade e a verificação de host. Não permita execução livre de comandos para resolver essa configuração. Uma nova coleta assinada deve retornar `fleet`, `access_diagnostics` e `integrity_diagnostics`; campos ausentes continuam sendo cobertura incompleta. Esse ajuste de bancada foi verificado na [homologação Debian GUI dev.6](../qualifications/debian-gui-dev6-20261209/RESULTADOS.md).

## 2. Ver a saúde da frota

```bash
sg machine-collect --organization ID_ORG
sg dashboard --organization ID_ORG --export-dir "$GUARDIAN_STATE/painel-001"
```

Abra o caminho `relatorio.html` mostrado na tela. O JSON correspondente serve para automação. Cada diretório de exportação deve ser novo, para não sobrescrever evidências.

O painel diferencia conexão não confirmada, verificação atrasada há mais de uma hora, mudanças observadas, atualizações, necessidade de reinício desconhecida e operações pendentes. Uma coleta que falha não renova o horário da última verificação. Cada consulta suporta até 1000 máquinas; use grupos menores. Não há promessa de alerta por e-mail ou notificação externa neste bloco: os alertas ficam no CLI/relatório.

## 3. Conferir mudanças inesperadas

A primeira coleta válida vira a referência inicial. Novas observações comparam distribuição, versão, kernel, pacotes, serviços, portas e as configurações de segurança observadas pelo Agent. Isso não é uma auditoria de todos os arquivos nem prova de ausência de invasão.

```bash
sg machine-history --organization ID_ORG --machine ID_MAQUINA
```

Se uma mudança foi intencional, revise a observação mais recente e aprove **o ID real dela**:

```bash
sg baseline-accept --organization ID_ORG --machine ID_MAQUINA --observation ID_OBSERVACAO
```

Somente administradores podem trocar a referência. O histórico anterior é conservado. Ausência de cobertura não deve ser interpretada como proteção confirmada. A observação de procfs é feita pelo Agent sem privilégio; recibos de alteração e verificação privilegiada continuam sob o broker existente.

## 4. Atualizações e reinícios

A versão 0.4.0-dev.5 acrescenta [diagnóstico de unattended-upgrades, timer, última tentativa e política de portas por papel](DIAGNOSTICO.md). A observação é somente leitura; a janela declarada não é aplicada ao sistema.


O Agent atualizado lê `apt list --upgradable`, sem atualizar listas nem instalar pacotes. Mostra quantos candidatos vêm de origem com `security`. Não substitui uma auditoria completa de CVEs. A idade do catálogo usa a lista de pacotes mais antiga encontrada; catálogo acima de 24 horas aparece antigo. Catálogo ausente fica desconhecido.

O arquivo `/var/run/reboot-required`, quando presente, indica reinício. Sua ausência **não comprova** que o Debian dispense reboot; o relatório mantém essa condição desconhecida. Agents antigos, sem os novos campos, aparecem com cobertura incompleta. Atualize-os pelo processo existente, sem regenerar identidades.

## Monitoramento contínuo leve

Um administrador autoriza a frequência. Operadores podem executar coletas; leitores podem consultar resultados.

```bash
sg monitor-schedule --organization ID_ORG --interval 900
sg monitor-tick --organization ID_ORG
```

A agenda é persistida. Para uso automático, o worker local da **conta proprietária do estado** processa as agendas aprovadas, sem depender de uma sessão de usuário que expire em 30 minutos:

```bash
python3 "$GUARDIAN_ROOT/guardian-saas.py" --state "$GUARDIAN_STATE" monitor-worker --limit 8
```

Esse worker apenas coleta. Não planeja, aplica, reinicia, altera pacotes nem chama recuperação. Organizações suspensas são ignoradas. Configure um timer systemd do usuário ou cron para chamar o comando com caminhos absolutos e o mesmo Python a cada minuto. No cron, substitua os caminhos por valores reais; não dependa da função `sg` ou de variáveis desta sessão. Use uma conta de serviço própria para execução 24 horas. No systemd do usuário, o funcionamento após logout depende da configuração de sessão/linger da máquina.

Cada chamada faz até 32 coletas (8 no exemplo); as mais antigas têm prioridade. O limite deve acompanhar o tamanho da frota e o tempo de SSH. Muitas máquinas em uma conta doméstica podem ficar atrasadas; o painel mostra isso. A agenda é marcada antes da coleta para evitar duas chamadas simultâneas do mesmo tick. Ela não oferece garantia de entrega exatamente uma vez.

## 5. Aplicar por grupos com piloto

Comece com **uma máquina**. O plano usa o catálogo, o broker, a verificação de recibos e o Workflow existentes.

```bash
sg operation-plan --organization ID_ORG --control SG-03-KPTR --machine ID_MAQUINA
```

Para selecionar um grupo explicitamente:

```bash
sg operation-plan --organization ID_ORG --control SG-03-KPTR --group piloto
```

Um plano aceita de 1 a 32 máquinas. A seleção é congelada; adicionar uma máquina ao grupo depois não a inclui no plano aprovado. Confira o plano com JSON, avalie o impacto, guarde o ID e copie seu hash de aprovação:

```bash
sg --json operation-show --organization ID_ORG --operation ID_OPERACAO
sg operation-apply --organization ID_ORG --operation ID_OPERACAO --approve HASH_REAL_DO_PLANO
```

Há verificações antes/depois, pausa para reboot e recuperação conforme o Workflow original. O fluxo não força uma aplicação após falha ou resultado incerto. Uma interrupção registra `needs_review`; use verificar antes de pensar em repetir. Não edite o banco para desbloquear uma operação. O controle persistente normalmente pausa no primeiro alvo até conferir o reboot; os demais ficam na fila. Esta interface não cria novos controles nem concede autorização privilegiada além dos contratos existentes.

Se um plano ainda não aplicado ficou obsoleto, cancele-o antes de criar outro para o mesmo controle/máquina:

```bash
sg operation-cancel --organization ID_ORG --operation ID_OPERACAO --confirm
```

Isso não restaura alterações. Após iniciar aplicação, é necessário verificar ou recuperar; um novo plano não pode contornar a pendência.

Os comandos JSON mantêm `ok=true` quando a chamada foi aceita; isso não significa que o hardening terminou. Examine `result.status` e os passos. `pending_reboot`, `paused`, `needs_review` e `dispatching_*` não são conclusão.

## 6. Relatório mensal

```bash
sg monthly-report --organization ID_ORG --month 2026-12 --export-dir "$GUARDIAN_STATE/mensal-2026-12-001"
```

O HTML explica situação, mudanças e operações; o JSON conserva os dados para ferramentas. O período é UTC. Operações são incluídas pela última atualização, e eventos administrativos mostram transições. A situação atual é identificada separadamente: não é uma reconstrução da posição no fim do mês. Cada seção histórica mostra até 1000 registros e informa truncamento. Exportação contém dados do cliente: mantenha privada.

## 7. Histórico e recuperação guiada

```bash
sg operation-show --organization ID_ORG --operation ID_OPERACAO
sg operation-verify --organization ID_ORG --operation ID_OPERACAO
sg operation-recover --organization ID_ORG --operation ID_OPERACAO --confirm
```

Recuperação delega ao Workflow existente e só alcança os alvos e transações do plano. Não altera máquinas que continuaram na fila. Reinício é feito pelo operador via acesso administrativo; depois execute verificar. Persistência e restauração após reboot só podem ser declaradas quando os recibos correspondentes confirmarem o estado.

Preserve **todo o diretório privado de estado**, incluindo `operations/`, e os backups/journals dos Agents. Um snapshot apenas do SQLite SaaS não contém os workspaces nem os backups remotos. Para uma cópia integral consistente do Controller, pare workers e operações, faça snapshot SQLite pelo procedimento existente e copie os workspaces privados enquanto não houver escrita. Não sobrescreva seu estado ativo para testar uma restauração. Não há novo backup de produção automático neste bloco.

A retomada não deve ser presumida quando o programa foi interrompido no meio do planejamento ou quando arquivos do workspace faltam. O estado `needs_review` pede inspeção; a ausência de arquivos não autoriza reaplicar cegamente.

## Validação e limites

Use a bateria SaaS durante alterações e a regressão completa no fim. `lab/saas_operations_acceptance.py` testa o CLI, SQLite e dois Agents locais em processos separados com verificação criptográfica real. Esse laboratório substitui SSH por uma ponte de processos; não é rede real, duas VMs ou hardening de máquina real. O teste da ligação com Workflow usa persistência real em arquivos e assinaturas reais, mas procfs, boot e transporte são fixtures. Homologação com broker root, SSH e reboot reais continua necessária antes de distribuição de produção.

O índice gerado `intelligence/STATE.json` não integra o hash do runtime: registrar evidências de uma execução não altera o código homologado. Catálogos e configurações executáveis continuam cobertos.
