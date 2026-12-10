# Assistente local de preparação — dev.11

O assistente funciona no computador do cliente. Não possui cliente HTTP, upload, conexão com banco remoto ou envio ao SaaS. A geração usa os modelos sintéticos locais; nenhuma IA remota é necessária. Ler estrutura e gerar arquivos utiliza CPU, RAM e disco locais.

## Começar pelo fluxo guiado

Na pasta do projeto, com Faker instalado no ambiente:

```bash
.venv/bin/python -m companies.labs scenario wizard --output "$HOME/guardian-labs/cenario-assistido-001"
```

1. Informe um identificador **fictício**, selecione o setor e o volume de teste.
2. Escolha `manual`, `sqlite`, `openapi` ou `settings`.
3. Para ler arquivo selecionado, confirme **COLETAR**. Nenhum arquivo de cliente é aberto antes dessa confirmação no assistente.
4. Em SQLite/OpenAPI, escolha os objetos pelo número da lista de tabelas/modelos. A lista contém somente nomes, não registros.
5. Abra o relatório privado `REVISAO.html`. Ele mostra a estrutura selecionada, as limitações e o que será criado.
6. Confirme **GERAR** para criar um novo SQLite fictício e arquivos JSON/CSV locais. Outra resposta preserva somente o rascunho. O banco de origem não recebe gravações.
7. Execute os checks e o ensaio de rollback no dataset gerado, conforme o guia de dados sintéticos.

A pasta precisa ser nova e ficar fora do código. O diretório é privado (0700), com arquivos sensíveis de perfil/revisão/consentimento em 0600. O perfil não guarda o caminho da fonte. Mantenha essa pasta no cliente; não a envie como pacote de suporte.

## Fontes disponíveis

| Fonte | O que é aproveitado | O que fica de fora |
|---|---|---|
| Manual | Perfil do setor, volume de teste e seed | Nenhum acesso ao sistema do cliente |
| SQLite local | Tabelas selecionadas, nomes/tipos de colunas, PK e relações declaradas | Registros, contagens de produção, defaults, CHECKs, triggers e views |
| OpenAPI 3 JSON local | Modelos selecionados com campos primitivos | Exemplos, defaults, descrições, servidores e credenciais; referências/modelos aninhados são recusados |
| Settings JSON | SO/versão principal e categorias/versões principais declaradas | Hosts, caminhos, variáveis de ambiente e campos desconhecidos |

O arquivo OpenAPI é lido localmente para extrair os modelos; exemplos eventualmente presentes não são preservados no perfil. Nenhum `$ref` remoto é buscado. O formato `settings` possui exemplo em `companies/labs/examples/settings.json` e não executa comandos ou varre pacotes instalados.

SQLite é aberto com `mode=ro`, `query_only=ON`, `trusted_schema=OFF` e transação de leitura. Só consultas de metadados das tabelas comuns permitidas são realizadas. O assistente não oferece conector PostgreSQL, MySQL ou SQL Server neste bloco. Fontes fora do escopo exigem adaptador ou esquema local revisado, não credenciais colocadas em JSON.

## O que os dois conjuntos gerados representam

- `generated/`: base didática do setor, com nomes fictícios, IDs por empresa, e-mails .test e regras aritméticas verificadas. Use `data check` e `data rehearse` nessa pasta.
- `customer-shape.sqlite3`, quando há estrutura selecionada: banco novo com nomes e tipos do esquema local, PK e valores de relações coerentes. Não contém registros da origem. Relações são conferidas por valores; o DDL original de FKs, CHECKs, defaults, triggers e índices não é importado. Esse banco não pertence ao manifesto do dataset do setor.

São conjuntos distintos. Não há mapeamento semântico automático entre “campo de cliente” e “regra do setor”, nem garantia de que a aplicação real aceite a amostra. Tipos incompatíveis em relações ou tabelas de referência não selecionadas interrompem a geração. Referências externas não são resolvidas acessando outros bancos.

A estrutura personalizada aceita até 32 tabelas/modelos, 128 colunas por tabela e 1.000 linhas fictícias por tabela. Modelos complexos e regras reais precisam de adaptação e testes próprios. Essas restrições evitam transformar uma coleta de metadados em execução arbitrária de SQL ou em cópia de produção.

## Consentimento e custos

**GERAR** autoriza somente a criação dos arquivos e do banco de teste local descritos na revisão. Não autoriza envio, exportação, alteração no banco original, reinício ou hardening. Se o rascunho mudar, o hash deixa de corresponder e a autorização é recusada. Uma geração já existente não é sobrescrita.

O registro `consent.jsonl` é um registro operacional local, protegido pela conta do SO. Não é assinatura digital, autenticação de SaaS ou autorização Ed25519 do broker, que permanece separado e inalterado.

Não existe cobrança de API de IA, hospedagem de datasets ou banco remoto neste assistente. Não é promessa de que o computador deixe de consumir recursos ou de que armazenamento externo configurado pelo cliente seja gratuito.

Qualquer futura transmissão precisará ser implementada separadamente, mostrando destino, finalidade, campos/volume e eventuais custos, com autorização explícita vinculada ao conteúdo e destino. A autorização de geração local não pode ser reutilizada para isso. Não há comando para habilitar upload agora.

## Exportação opcional, ainda local

Primeiro visualize o conteúdo reduzido:

```bash
.venv/bin/python -m companies.labs scenario export-preview "$HOME/guardian-labs/cenario-assistido-001"
```

O preview informa o hash que deve acompanhar a confirmação **EXPORTAR**:

```bash
.venv/bin/python -m companies.labs scenario export "$HOME/guardian-labs/cenario-assistido-001" --review-sha256 HASH_DO_PREVIEW --confirm EXPORTAR --output "$HOME/guardian-labs/perfil-revisado.json"
```

Esse comando apenas cria um arquivo novo no destino escolhido. Não o envia. Ele substitui nomes de tabelas/campos por aliases, usa empresa genérica e exclui registros e caminhos. Preserve a distinção: estrutura e relações ainda podem revelar características da aplicação; a redução não é garantia matemática de anonimato.

Escolha uma pasta sob seu controle. Pastas de rede ou sincronizadas podem ser transmitidas pelo próprio SO/serviço de sincronização; o assistente não controla esses serviços. Compartilhar esse arquivo depois é uma decisão separada do cliente.

## Automação explícita

```bash
.venv/bin/python -m companies.labs scenario prepare --company cliente-demo --sector ecommerce --records 20 --sqlite /CAMINHO/LOCAL/aplicacao.sqlite3 --select customers --select orders --read-schema --output "$HOME/guardian-labs/rascunho-001"
.venv/bin/python -m companies.labs scenario review "$HOME/guardian-labs/rascunho-001"
.venv/bin/python -m companies.labs scenario approve "$HOME/guardian-labs/rascunho-001" --review-sha256 HASH_DA_REVISAO --confirm GERAR
.venv/bin/python -m companies.labs scenario generate "$HOME/guardian-labs/rascunho-001"
```

A API pública `companies.labs.prepare_scenario` aceita metadados já coletados; ela não coleta silenciosamente outra fonte nem elimina a revisão. O código/estado local continua sob controle da conta do operador.

## Setores preparados

Bancário, comércio, indústria, administração pública, logística, e-commerce, serviços/terceirização, agro, saúde, educação, seguros, construção, concessionárias e terceiro setor. São 14 perfis didáticos, não aplicações completas ou certificações setoriais.

```bash
.venv/bin/python -m companies.labs data suite companies/labs/examples/all-sectors.json --output "$HOME/guardian-labs/todos-setores-001"
```

As regras acrescentadas conferem sequência de entrega, captura/reembolso, horas e teto contratual, produção agrícola/estoque, cobrança de atendimento, capacidade de turma, cobertura de seguro, orçamento de obra, consumo/fatura e saldo de doações/despesas. Nenhum perfil substitui regras clínicas, regulatórias, tributárias ou de um ERP real.

## Critério de teste

A validação local deve demonstrar leitura só de metadados, ausência de valores de clientes nos arquivos, nenhuma conexão de rede no fluxo, revisão/consentimentos separados, recusa após alteração, exportação reduzida, integridade e rollback SQLite. Não executar testes contra um banco real sem seleção e autorização do operador. Testes unitários/CLI não homologam produção, hardening ou reboot.
