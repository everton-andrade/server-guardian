# Validação simples da API — 23/11/2026

Correções: nomes com byte NUL ou Unicode inválido passam a ser rejeitados como erro de validação, sem causar 503/500. Respostas de validação preservam detail, removendo a cópia do input. OpenAPI documenta os erros de domínio existentes e as restrições ASCII da chave de idempotência. UUIDs de entrada usam a forma canônica 8-4-4-4-12. Valores monetários continuam inteiros estritos.

JSON recebe Cache-Control: no-store e respostas recebem X-Content-Type-Options: nosniff. pip26.3 está fixado na dependência da aplicação de referência e pytest9.2.0 no ambiente de testes. O instalador assegura leitura dos arquivos públicos do ambiente virtual pelo usuário do serviço, inclusive quando chamado com umask restritiva; credenciais conservam permissões privadas explícitas.

Validação: suíte principal em Python3.10/3.12/3.13; seis testes locais específicos de validação/cabeçalhos e nove testes de declarações malformadas. API/PostgreSQL de referência exercitados por sete verificações funcionais em VM Ubuntu, incluindo idempotência, isolamento, concorrência, webhook e invariantes SQL. O ensaio de recuperação usa checkpoint da VM isolada, incluindo dados sintéticos; não é downgrade nativo do banco do produto.

Limites: varreduras ativas pausadas por decisão do usuário. Os resultados iniciais Schemathesis/ZAP não equivalem à reauditoria da versão corrigida. O tratamento estrito de números inteiros conserva uma divergência de representação com JSON Schema que aceita números como 1.0. Autenticação HMAC de webhook depende de teste específico, não de bearer genérico.

A avaliação inicial de pacotes Ubuntu apontou pendências de atualização, com alertas críticos concentrados no pacote de módulos do kernel6.8.0-147. Os registros do scanner não comprovam exploração ou aplicabilidade de cada módulo. A atualização do kernel e a reavaliação dos pacotes permanecem pendentes; este bloco não declara o SO livre de vulnerabilidades. A base anterior, com índice Lynis87 medido, foi preservada e essa nota não foi atribuída novamente à versão corrigida sem medição.

Instalação da aplicação de referência: instruções em lab/reference_api/README.md. Ela usa dados e pagamentos simulados, escuta somente em loopback e não substitui um serviço bancário. Arquivos de VM, chaves e relatórios brutos com autenticação ficam fora do ZIP de código.
