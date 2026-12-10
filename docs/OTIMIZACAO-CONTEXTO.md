# Manutenção com menos contexto

O objetivo é localizar implementação e evidências, reduzir a saída enviada à IA e evitar repetições desnecessárias. Não tornar o código obscuro nem remover verificações.

## Um motor de testes

`guardian-test.py` é o executor. `tools/saas_checks.py` é um wrapper compatível e usa o mesmo motor, formato de resumo, log e JUnit. Não há dois mecanismos independentes de execução.

```bash
python3 guardian-test.py --battery auth --output /tmp/guardian-auth-001
python3 guardian-test.py --battery tenants --output /tmp/guardian-tenants-001
python3 guardian-test.py --battery cli --output /tmp/guardian-cli-001
python3 tools/saas_checks.py block --output /tmp/guardian-saas-001
```

Cada diretório precisa ser novo. As baterias incluem os guards de política assinada, recibos e isolamento. A bateria auth também verifica a autenticação existente do Controller. Log completo, JUnit, contagens, arquivos selecionados, hashes e fingerprint ficam em disco. O terminal recebe só um JSON curto. Falhas e skips não viram aprovação; erro de coleta é inconclusivo/falha.

```bash
python3 guardian-test.py --changed --base HEAD --output /tmp/guardian-alteracoes-001
python3 guardian-test.py --full --output /tmp/guardian-completo-001
```

Use a revisão base adequada: HEAD sozinho não inclui alterações já commitadas. `--file` é uma seleção explícita, não descoberta completa de alterações. Mudanças SaaS mapeadas executam toda a bateria do domínio e a autenticação existente; arquivos desconhecidos ou seleção vazia caem na suíte completa. Baterias manuais são escopos explícitos e não descobrem sozinhas todas as dependências. Não há cache de aprovação: cada comando executa pytest.

## Contexto por componente

```bash
python3 guardian-dev.py contexto saas-cli
python3 guardian-dev.py contexto saas-auth --source
python3 guardian-dev.py contexto dev-tools
python3 guardian-dev.py impacto tools/saas/storage.py
```

Sem `--source`, a saída traz contratos, referências, símbolos e hashes. Com `--source`, carrega os arquivos selecionados. Dependências transitivas do catálogo são incluídas. O catálogo ainda é curado: não é análise automática completa do programa. Antes de editar, leia os arquivos necessários e confira alterações não mapeadas.

## Estado curto entre tarefas

```bash
python3 guardian-dev.py estado --refresh --summary /tmp/guardian-saas-001/summary.json --summary /tmp/guardian-completo-001/summary.json
python3 guardian-dev.py estado
```

`intelligence/STATE.json` registra versão, foco, fingerprint e referências das evidências informadas. O leitor reconfere hashes e contagens do JUnit; evidencia alteração de código ou perda/adulteração dos logs. O fingerprint cobre código, testes e configuração relevantes, não todos os documentos ou o ambiente completo. Sem evidência não há aprovação presumida. O estado é um índice de retomada, não autorização de execução.

Após alterar o catálogo ou suas fontes, gere os guias: `python3 guardian-dev.py docs`. O CI continua verificando `docs --check`.

## Medição reproduzível

```bash
python3 guardian-dev.py economia --component saas-cli --summary /tmp/guardian-saas-001/summary.json --summary /tmp/guardian-completo-001/summary.json --output /tmp/guardian-economia.json
```

A comparação separa índice, fontes selecionadas, todo o Python do repositório, log completo e resumo. O índice não substitui o código. A referência de todo Python inclui arquivos não relacionados à tarefa; porcentagens desse contraste não são economia comprovada em tarefas reais.

Tokens são contados somente quando tiktoken e o vocabulário o200k_base validado por SHA256 estiverem disponíveis localmente. Sem isso, tokens ficam nulos com o motivo; bytes não são convertidos por uma estimativa arbitrária. O comando padrão não baixa vocabulário. Download explícito e limitado:

```bash
python3 guardian-dev.py economia --download-tokenizer --output /tmp/guardian-economia.json
```

A contagem é do encoding indicado e dos artefatos fornecidos. Não mede tokens faturados, contexto oculto, histórico da conversa, tentativas, tempo de raciocínio ou produtividade. Comparações de testes registram se checkout de código e Python coincidem. Mesmo resultados verdes nas seleções e na suíte total não provam cobertura equivalente para defeitos arbitrários.

## Escopo preservado

Debian 13 CLI primeiro, GUI somente após validar o bloco. Nenhuma VM é iniciada por estas ferramentas. Não recriar Ubuntu: suas imagens foram retiradas por decisão do proprietário. Evidências antigas mantêm seus runtimes; a versão 0.4.0-dev.3 não herda automaticamente homologação de versões anteriores.
