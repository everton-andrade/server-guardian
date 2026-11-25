# Testes de grupos explícitos e rollback

Executados em 19 de novembro de 2026. Resultado da seleção de testes de orquestração, rollback de rede, recuperação e hardlinks: 23 aprovados em 0,77 s.

Quatro novos casos exercitam duas fronteiras de integração.

1. Um arquivo de destinos representa o grupo selecionado. Com um e com quatro workers, uma máquina retorna um manifesto assinado e outra produz timeout. O orquestrador verifica a assinatura do manifesto e registra success para a primeira e pending_reconciliation para a segunda. A terceira máquina, fora da seleção, recebe zero chamadas. O journal reaberto conserva os resultados.
2. O rollback é interrompido antes ou depois da restauração do valor. O journal SQLite real conserva a fase restoring. A chamada seguinte conclui a restauração e uma repetição mantém o resultado. Os valores simulados das outras duas máquinas permanecem iguais. PRAGMA integrity_check retorna ok.

Esses casos executam código de produção do orquestrador e das transições do broker. O transporte SSH é substituído por um transporte de teste e a escrita no kernel por valores em memória. A seleção explícita de destinos é suportada pelo orquestrador existente. O cadastro persistente de grupos, a rotação da amostra e o controle automático do lote após a piloto dependem de implementação.

O teste de recuperação chama a transição interna do broker. A recuperação administrativa autônoma pelo console continua dependendo de uma entrada autorizada própria.

Comando reproduzível na raiz, usando o ambiente Python com as dependências do projeto instaladas:

```bash
PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1 python -m pytest -q --import-mode=importlib tests/test_group_rollback.py tests/test_hardlinks_control.py tests/test_network_rollback.py tests/test_p2_recovery_acceptance.py sg-module00-controller-agent-v0.1/tests/test_orchestration.py
```
