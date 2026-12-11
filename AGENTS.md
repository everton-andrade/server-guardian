# Manutenção com contexto reduzido

- A holding inclui Guardian Pentest (catálogo defensivo), Guardian Response (atendimento restrito de incidentes) e as quatro empresas da organização original: `companies/platform` (Systems + SaaS), `labs`, `audit`, `commerce`. Leia `docs/ARQUITETURA-4-EMPRESAS.md` e o AGENTS da empresa. Descubra a fonte com `guardian-holding.py source CAMINHO`; não edite redirecionadores. Cápsulas seladas preservam instaladores/protocolos e contratos de cópia isolada.
- Baterias por empresa: `guardian-test.py --battery platform|labs|audit|commerce|response|pentest --output DIRETORIO_NOVO`. Novas importações entre empresas precisam de contrato; não importar setores privados de outra empresa. A refatoração atual deve permanecer sem commit/push, até instrução posterior do proprietário.
- Começar por `python3 guardian-dev.py estado`; conferir frescor e limitações. Se ausente, gerar com `estado --refresh`. Estado não é cache de aprovação.
- Para SaaS, consultar `python3 guardian-dev.py contexto saas-cli` ou o componente específico. Código só com `--source`, seguido da leitura dos arquivos necessários. Catálogo é curado, não um grafo completo.
- Consultar `guardian-dev.py impacto CAMINHO`. Arquivo desconhecido não significa ausência de impacto.
- Preferir `guardian-test.py --changed --base REV --output DIRETORIO_NOVO` durante alterações mapeadas; a referência precisa incluir commits relevantes, não somente mudanças ainda não commitadas.
- Baterias explícitas: `guardian-test.py --battery auth|tenants|cli|persistence|training|block|neighbors --output DIRETORIO_NOVO`. O wrapper `tools/saas_checks.py` continua disponível e usa o mesmo motor.
- Resumo no terminal; logs/JUnit completos em disco. Ler detalhes da falha quando necessário; não ocultar erros nem eliminar verificações para economizar contexto.
- Regressão completa ao concluir o bloco, antes do pacote. Ensaios funcionais/nativos apenas quando aplicáveis; testes unitários não são homologação física.
- Atualizar o catálogo, gerar documentação e registrar resumos reais com `guardian-dev.py estado --refresh --summary CAMINHO/summary.json`.
- Ordem: Debian 13 CLI, validação completa do bloco, depois GUI. Ubuntu está pausado e suas imagens foram removidas por solicitação do proprietário. Não recriar VMs sem nova instrução.
- Preservar broker, Ed25519, proteção contra replay, evidências, backup e rollback. Não publicar chaves, tokens, bancos privados ou discos.
- Medições de bytes ou tokens de arquivos não equivalem a consumo total da conversa ou cobrança da API.
