# SG08-C02 — Contrato de ponte SG00/SG08

A ponte é **somente consultiva**. Reúne o resultado de `sg00_execution_policy.evaluate` com o resultado de `validate_entitlement` do Módulo 08; nenhuma saída autoriza execução.

- `new_hardening`: somente uma licença `eligible` e um preflight operacional aprovado permitem avançar ao **planejamento**.
- `continue_transaction`: não revalida licença; requer vínculo comprovado no journal confiável e autorização operacional independente.
- `rollback`, recuperação de transações e conectividade, verificação de evidências, exportação de relatórios existentes e diagnóstico de recuperação: **não dependem de licença**. As respectivas autorizações técnicas continuam obrigatórias.
- Rejeições do Módulo 00 têm prioridade e não podem ser superadas pela licença.
- Todas as decisões retornam `execution_permitted=false`.

**Limitação:** os arquivos recebidos descrevem apenas interfaces de preflight e um orquestrador somente-leitura. Não incluem a implementação operacional completa do broker, autorização de transações ou o `sg00_control_registry.py`. Portanto, esta entrega **não comprova rollback real** nem conecta um gate a uma entrada operacional de produção. Um Controller confiável deve obter os resultados diretamente dos módulos homologados e validar no journal a identidade de qualquer transação em andamento. Não confiar em valores de decisão fornecidos por clientes.

A homologação C02 integral permanece pendente de testes com os componentes reais e aprovação de mudança pelo proprietário do Módulo 00.
