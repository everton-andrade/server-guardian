## Controle entregue

Informe o identificador, versão, recurso, efeito desejado e sistemas compatíveis.

Informe o resultado de tools/contribute_control.py check contra o catálogo da base. Explique qualquer conflito com configurações persistentes ou ferramentas de gestão. A contribuição de uma família existente deve usar seu executor comum.

## Compatibilidade e recuperação

Descreva aplicações que dependem do comportamento alterado, condições anteriores à mudança e o estado que o rollback deve restaurar. Para controles de runtime, inclua o comportamento esperado após reboot.

## Evidências executadas

Anexe resultados de idempotência, máquina já conforme, interrupção, restauração e teste real nas versões de Ubuntu/Debian declaradas. Identifique a revisão e as imagens usadas. Os recibos devem conter apenas dados públicos ou sanitizados.

Se mencionar aumento do índice Lynis, inclua relatórios originais antes/depois, versão e perfil idênticos, cobertura e resultado após rollback. Identifique explicitamente qualquer baseline alterada para um teste de recuperação; ela não serve para divulgar ganho real no índice.

## Revisão do mantenedor

Antes de incluir na versão, confira o escopo privilegiado, o backup, a recuperação e os testes das aplicações. Mudanças de executor ou autorização exigem revisão do comportamento dos chamadores existentes.
