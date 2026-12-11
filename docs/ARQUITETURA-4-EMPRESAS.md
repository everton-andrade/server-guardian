# Server Guardian — quatro empresas no mesmo monorepo

A dev.8 organizou a holding em quatro empresas. A [Guardian Response](../companies/response/README.md) acrescenta uma quinta empresa para atendimento interno de incidentes, com estado próprio e coleta de triagem pela Platform. A sexta empresa, [Guardian Pentest](../companies/pentest/README.md), mantém o catálogo do exercício defensivo medido pelo Labs. **Systems e SaaS pertencem à mesma empresa, Guardian Platform.** Os setores têm contratos e responsabilidades próprios, sem exigir quatro servidores ou quatro VMs. O foco de sistema continua Debian 13 CLI e GUI; Ubuntu permanece pausado.

| Empresa | Setores e responsabilidade |
|---|---|
| `companies/platform` | Hardening, Controller/Agent, contas SaaS, treinamento, interface e distribuição do programa |
| `companies/labs` | VMs, cenários, preparação da bancada e execução dos ensaios; contrato de perfil representativo de cliente |
| `companies/audit` | Diagnósticos, análise de evidências, critérios de aprovação e verificações de qualidade |
| `companies/commerce` | Verificação de licenças SG08; setores reservados para cobrança e faturamento |

A dev.8 introduziu a separação. A dev.9 acrescenta cobrança e documentos em simulação, com integrações reais bloqueadas, e preparação de réplica sem iniciar VM. [Consulte os limites atuais](saas/COBRANCA-E-REPLICAS.md). O gerenciador de VMs já existente foi preservado.

## Fronteiras

```mermaid
flowchart LR
  L[Guardian Labs: prepara o cenário] --> P[Guardian Platform: sistemas e SaaS]
  P --> A[Guardian Audit: verifica o resultado]
  A --> P
  C[Guardian Commerce: elegibilidade contratual] --> P
```

Platform altera o sistema somente através da autorização/broker existentes. Labs executa ensaios em ambientes explicitamente selecionados. Audit verifica sem ganhar uma nova rota de aplicação privilegiada. Commerce verifica documentos comerciais; sua autenticação não substitui autorização operacional e não pode bloquear a recuperação por uma nova regra implícita.

As bibliotecas de assinatura, identidade e verificação permanecem compartilhadas por contrato. Elas não constituem uma quinta empresa. A independência aqui é de responsabilidade, interfaces, estado e testes; não significa serviços públicos implantados ou ausência de dependências de SDK.

## Implementação e compatibilidade

271 implementações Python foram organizadas em `companies/EMPRESA/sectors/`. Existe somente uma implementação editável de cada módulo redirecionado. Os arquivos antigos são entradas pequenas de compatibilidade, que carregam a fonte indicada em `holding/legacy-map.json`.

As chamadas existentes continuam válidas: `guardian-saas.py`, `guardian-ops.py`, `guardian-diagnostics.py`, comandos de laboratório e imports antigos. O carregador mantém `__file__` no caminho compatível para preservar a localização dos recursos. Código de funções e tracebacks apontam para a fonte da empresa. Não execute arquivos privados de setor diretamente; use as APIs ou comandos públicos.

**Edite a implementação, não o redirecionador.** Para localizá-la:

```bash
python3 guardian-holding.py source tools/saas/service.py
python3 guardian-dev.py contexto saas-cli --source
```

O contexto de desenvolvimento mostra o caminho compatível e `implementation`, cuja fonte e hash são apresentados. `impacto` aceita o caminho antigo ou o da empresa. O seletor de testes converte o caminho da implementação para a rota já conhecida e conserva os guards obrigatórios.

Recursos, fixtures e entradas de instalação continuam nos caminhos publicados. Código copiado isoladamente para VMs, SDK SG00, runtime privilegiado e autoridade SG08 foram mantidos como cápsulas com hashes em `holding/sealed-capsules.json`. Isso preserva instalação, wheel, recepção de evidências e recuperação sem reimplementar criptografia ou autorização.

As dependências entre empresas que já existiam estão declaradas em `holding/library-ports.json`. Novas importações entre empresas exigem atualização explícita do contrato e testes; importação direta de setores privados de outra empresa é recusada pelo verificador. Essa verificação estática não substitui as permissões do sistema e a autorização criptográfica.

## Comandos e testes por empresa

```bash
python3 guardian-holding.py inventory
python3 guardian-holding.py check
python3 -m companies.platform about
python3 -m companies.labs about
python3 -m companies.audit about
python3 -m companies.commerce about
```

Os comandos não iniciam serviços, VMs, campanhas ou cobranças automaticamente.

| Empresa | Exemplo de execução explícita | Bateria |
|---|---|---|
| Platform | `python3 -m companies.platform saas --help` | `guardian-test.py --battery platform --output NOVO_DIR` |
| Labs | `python3 -m companies.labs manage --help` | `guardian-test.py --battery labs --output NOVO_DIR` |
| Audit | `python3 -m companies.audit diagnose --help` | `guardian-test.py --battery audit --output NOVO_DIR` |
| Commerce | `python3 -m companies.commerce distribution --help` | `guardian-test.py --battery commerce --output NOVO_DIR` |

Use o Python do ambiente de testes preparado. Cada bateria inclui os guards de segurança existentes. A suíte completa continua obrigatória ao fechar uma alteração ampla. `guardian-holding.py test EMPRESA --output NOVO_DIR` é outro acesso ao mesmo motor.

As APIs em `companies.EMPRESA.api` têm identificação `sg.company.EMPRESA.v1`. São portas locais para os mecanismos existentes. A versão/estado de cada empresa fica em `company.json`, inclusive setores planejados. O produto integrado possui sua própria versão de desenvolvimento.

## Dados e segredos

- Platform possui o estado SaaS, as identidades de Controller/Agent e os mecanismos locais de backup/rollback. A separação entre conta do serviço e broker root permanece.
- Labs mantém discos, overlays, sementes e credenciais de transporte fora do código. A organização não cria novas VMs; o limite permanece até três na bancada.
- Audit possui relatórios e evidências, mantendo o vínculo com o runtime que foi realmente testado. Não promove teste unitário a homologação nativa.
- Commerce possui contratos de licença, ativação e revogação existentes. A dev.9 possui banco Commerce separado para o fluxo simulado; integração fiscal real não foi criada.

Uma empresa não recebe autorização para consultar ou alterar o banco de outra apenas por compartilhar o repositório. Os acessos existentes são feitos pelos SDKs/portas declarados. A refatoração não migrou dados privados nem regenerou identidades.

## Perfil mínimo para uma réplica

`companies.labs.profiles.validate_profile` aceita o contrato `sg.lab.profile.v1`: distribuição/versão/arquitetura/kernel, papel da máquina, pacotes/versões e serviços/estado esperado, com limites de tamanho e campos permitidos. Credenciais, dumps, variáveis de ambiente, instruções e campos desconhecidos são recusados.

```json
{
  "schema": "sg.lab.profile.v1",
  "os": {"id": "debian", "version": "13", "architecture": "amd64", "kernel": "6.12.118"},
  "role": "application",
  "packages": [{"name": "postgresql", "version": "17.12"}],
  "services": [{"name": "postgresql.service", "expected_state": "active"}]
}
```

Confira com `python3 guardian-holding.py profile-check PERFIL.json`. É dado declarativo, nunca um script. O resultado é `representative_only`: não prova clone exato, não importa dados de aplicações e não coleta automaticamente informações do cliente. Revise antes de exportar; nenhuma validação consegue garantir ausência de informação sensível inserida intencionalmente em um campo permitido. A dev.9 prepara overlay e cloud-init a partir de imagem limpa aprovada. Coleta automática, boot, verificação do perfil real e contratos de aplicações continuam pendentes.

## ZIP sem commit

Para preservar esta entrega somente no ambiente:

```bash
python3 guardian-holding.py package --output /CAMINHO/FORA/DO/CODIGO/server-guardian.zip
```

O pacote usa os arquivos atuais, incluindo implementações novas ainda não commitadas. Não executa `git add`, commit ou push. O manifesto identifica explicitamente um snapshot da árvore de trabalho, com hashes por arquivo. O instalador mantém suas verificações de integridade.

Discos, bancos, capturas de mensagens, senhas e chaves privadas são recusados. Seis WAV históricos já públicos são preservados somente pelos hashes declarados: são tons sintéticos de evidência anterior, sem microfone. O empacotador tradicional por revisão Git continua disponível para revisões já commitadas.

## Limites da refatoração

Não é uma implantação de quatro microsserviços ou quatro pacotes pip autossuficientes. As empresas usam contratos locais e SDKs legados versionados; os pontos de entrada e dados publicados continuam estáveis. SDKs e recursos de compatibilidade integram o pacote completo.

A reorganização não homologa automaticamente o novo runtime em Debian CLI/GUI, não reinicia clientes, não envia e-mails, não faz cobrança real e não recria Ubuntu. O relatório desta rodada deve informar os testes efetivamente executados e os limites restantes.
