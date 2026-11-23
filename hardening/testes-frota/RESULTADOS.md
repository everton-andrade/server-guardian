# Primeira rodada de testes da arquitetura de frota

Execução em 19 de novembro de 2026 sobre a base distribuída.

A regressão completa passou com 1252 testes aprovados e um ignorado. Sete testes adicionais de isolamento passaram usando recibos assinados anteriormente por três VMs. Foram exercitados o aceite do recibo pelo pin correto, a recusa de recibos de outra VM, a recusa de uma transação anterior como resposta a uma nova requisição e a adulteração do identificador do servidor. Esses sete testes executam a verificação criptográfica offline.

O teste de compatibilidade entre a árvore anterior e a candidata passou, incluindo auditoria com versões mistas, evidências anteriores, replay, recuperação de transação em fixture e integridade SQLite.

## Cenários de aceitação ainda bloqueados

| Cenário aprovado pelo usuário | Dependência de implementação |
| --- | --- |
| Uma amostra de cada grupo, com alternância entre rodadas | Inventário operacional de grupos e agendador persistente |
| Uma VM indisponível deixa as demais seguirem na auditoria | Executor de tarefas com estado por destino |
| Falha da piloto pausa o lote e preserva as demais VMs | Orquestrador de lotes e verificações por grupo |
| Substituta herda vaga e histórico com identidade nova | Fluxo administrativo de substituição e revogação |
| Administrador recupera pelo console com Controller indisponível | Entrada local autenticada de recuperação e sincronização posterior |

O registro SG08 existente administra vagas de licença. A implementação atual de sg-hardlinks expõe init, enroll, broker, verify e run. O rollback atual depende de uma requisição do Controller assinada. A opção aprovada de recuperação autônoma pelo console requer uma entrada operacional própria e testes de autorização.

A rodada atual valida a base para avançar na implementação da frota. O laboratório anterior com Ubuntu e Debian está documentado em ../RESULTADOS.md. As VMs permaneceram desligadas nesta rodada.
