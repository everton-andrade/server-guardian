# Escolher segurança sem aplicar alterações por surpresa

O assistente local prepara uma escolha e mostra seu impacto. Não envia dados, não instala pacotes e não muda configurações. Funciona primeiro no CLI; o HTML pode ser aberto no navegador do Debian com interface gráfica.

## Começar

Na pasta do projeto, com o Python/dependências do projeto instalados:

```bash
python3 guardian-standards.py wizard --output "$HOME/guardian-escolha-01"
```

Escolha Recomendado para começar. Revise `PREVIA.html` nessa pasta. Se não quiser responder perguntas agora:

```bash
python3 guardian-standards.py template --mode recommended --output "$HOME/guardian-escolha-01"
```

A pasta contém `policy.json` (configuração para máquina), `preview.json` (decisões e bloqueios para integração) e `PREVIA.html` (leitura humana). Os arquivos são privados e a pasta precisa ser nova. Eles podem conter nomes de responsáveis e justificativas; não os publique no Git.

## O que está realmente disponível

- **Recomendado:** baseline interna Guardian; cinco controles de sysctl do catálogo existente. Não é implementação do CIS.
- **Reforçado:** solicita CIS Level 2, mas permanece bloqueado porque não há benchmark exato/mapeamento validado para Debian 13 nesta entrega.
- **Personalizado:** seleciona referência principal, adicionais e blocos. Escolher uma referência não implementa seus requisitos.

CIS L1/L2, STIG, NIST High, PCI DSS e ISO aparecem como referências com versão/escopo/limitações explícitos. Não há certificação, auditoria oficial, nem declaração de cobertura integral. Obrigações setoriais exigem análise de escopo antes de aplicação. Um benchmark externo deve ser obtido em fonte autorizada, fixado em versão, mapeado e validado antes de habilitar sua execução. Nenhum conteúdo licenciado desses benchmarks foi incorporado.

Os blocos são kernel, acesso, rede, manutenção, logs, armazenamento, aplicações e governança. Só kernel possui recomendações executáveis mapeadas neste assistente; outros blocos ficam pendentes. Isso não significa que outras funções ou controles do projeto tenham sido removidos. O papel da máquina é contexto da escolha; não substitui identidade/autorização do Agent nem comprova configuração real de todos os alvos.

## Impacto e janela

Nenhum impacto é aceito por padrão. Os cinco controles podem afetar depuração do kernel, criação de links de arquivos e FIFOs compartilhados. Login/senhas, rede, reinício de serviço e reboot são categorias previstas, sem novas implementações nesta entrega.

A janela usa timezone IANA, dias de 0 (segunda) a 6 (domingo), início e fim HH:MM. Aceita atravessar meia-noite. O fim é exclusivo. Sem janela a aplicação fica bloqueada; fora dela pode preparar uma revisão, mas não aplicar. A janela não agenda tarefas, reinícios ou atualizações automáticas. A aplicação verifica o horário ao entrar; não interrompe uma transação segura porque o relógio atravessou o fim da janela.

## Conflitos e exceções

Recomendações idênticas são deduplicadas preservando todas as origens. Uma divergência exige decisão por recurso em `decisions`, com o ID da origem escolhida. A referência principal apenas sugere um valor: não decide silenciosamente. Obrigações mandatórias incompatíveis bloqueiam; nenhuma preferência pode sobrepor uma obrigação mandatória. A seleção de uma opção não torna os requisitos rejeitados conformes.

Exceções usam exatamente: `source`, `resource`, `reason`, `owner`, `reviewer`, `approved_at`, `expires_at`, `compensating_controls`. Datas ISO-8601 devem incluir timezone; controles compensatórios são uma lista não vazia. Responsável e revisor são declarações registradas pelo operador local, sem autenticação de duas pessoas nesta versão. Não envie segredos nas justificativas. Exceção vencida, futura, duplicada ou sem recomendação selecionada bloqueia. Obrigação mandatória não pode receber exceção. A exceção permanece visível como requisito dispensado **sem conformidade**.

Após editar a política, gere outra revisão em pasta nova:

```bash
python3 guardian-standards.py preview "$HOME/guardian-escolha-01/policy.json" --output "$HOME/guardian-revisao-02"
```

## Aplicar pelo fluxo existente

Pré-requisito: workspace privado já inicializado, grupo e Agents cadastrados com identidades/pins e verificações da aplicação, conforme [operação](../../README.md). O assistente não configura SSH, não cadastra uma máquina por suposição e não cria credenciais.

1. Vincule a política revisada ao workspace existente (uma vez):

```bash
python3 guardian-standards.py attach "$HOME/guardian-revisao-02/policy.json" --state "$HOME/guardian-operacao"
```

2. Prepare **um controle** aceito:

```bash
python3 guardian-standards.py plan SG-03-KPTR --state "$HOME/guardian-operacao"
```

Isso usa a auditoria fresca e o plano nativos; se qualquer pré-requisito falhar, não há aplicação. O resultado inclui `binding.approval_hash`. Revise o plano real, os alvos e a política antes de copiar esse hash. A revisão vale por 15 minutos. Para renovar um plano ou escolher outro controle, use um novo workspace de operação e mantenha o anterior para verificação/recuperação; os planos existentes são preservados.

3. Dentro da janela, substitua o texto abaixo pelo hash exibido:

```bash
python3 guardian-standards.py apply --state "$HOME/guardian-operacao" --approve HASH_DA_REVISAO
```

A execução continua no broker existente. O aceite cobre política, decisões, catálogo e bytes do plano; mudança em qualquer um invalida o aceite. Os controles de identidade, assinaturas, replay, saúde das aplicações, backup, persistência e rollback continuam no backend existente. O hash da revisão é um vínculo local, não uma assinatura nem nova autorização privilegiada. A janela não substitui o aceite explícito.

Verificação e recuperação continuam disponíveis, mesmo com política inválida/vencida:

```bash
python3 guardian-ops.py --state "$HOME/guardian-operacao" verificar
python3 guardian-ops.py --state "$HOME/guardian-operacao" recuperar --confirm
python3 guardian-ops.py --state "$HOME/guardian-operacao" relatorio
```

Se o backend indicar reboot pendente, siga seu fluxo existente e verifique novamente. Este bloco não homologa reboot nativo nem amplia cobertura para outros controles.

O guard é opcional e vale para workspaces vinculados usando `guardian-ops`/`guardian-standards`. O CLI antigo de aplicação nesses workspaces também exige `--policy-approve`. Workspaces antigos e APIs de baixo nível continuam com o contrato original. Isso **não é uma barreira contra o dono do sistema**: ele pode editar/remover arquivos ou executar ferramentas administrativas por fora. Política corporativa obrigatória/resistente ao administrador exigiria outro escopo e revisão de autorização.

## Validar sem custo de serviços externos

```bash
python3 guardian-test.py --battery standards --output "$HOME/guardian-testes-perfis-01"
```

Inclui guards de segurança existentes. Testes de resolução e da integração local não equivalem à auditoria de um benchmark, eficácia dos controles compensatórios ou homologação nativa de uma máquina cliente.
