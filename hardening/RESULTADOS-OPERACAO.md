# Aceitação do fluxo operacional — 20/11/2026

A nova CLI guardian-ops.py integrou os comandos existentes de cadastro, auditoria, planejamento, aplicação, reconciliação, recuperação e resumo. O instalador do Controller prepara um ambiente Python isolado; a instalação inicial do Agent e a confirmação de confiança seguem FROTA.md. O broker e seus mecanismos de autorização não foram reimplementados.

A aceitação real reutilizou duas VMs já cadastradas: Ubuntu 22.04 e Ubuntu 24.04. Executou iniciar, auditar, planejar KPTR, aprovar pelo hash exato, aplicar, recuperar e gerar relatório. A piloto recebeu aplicação persistente e ficou pending_reboot. Foi recuperada no mesmo boot com recibo verificado, enquanto a segunda VM continuou queued. Não houve reboot neste ensaio da nova CLI; os ensaios anteriores de seis reboots pertencem ao bloco de API, não a esta aceitação.

A regressão passou com 1.410 testes e dois conjuntos não executados. Os cinco testes novos cobrem aprovação divergente, auditoria malsucedida, proteção de políticas preexistentes e pares na fila, escape/omissão de detalhes privados no relatório e bootstrap vazio sem autorização para auditar. O cadastro interativo existente foi reutilizado, mas não foi repetido com identidade nova neste ensaio. O instalador do Controller teve sintaxe verificada; não foi reinstalado por download em uma máquina limpa nesta rodada.

O resumo distingue recuperação com pares na fila do rollout completo. O status original do journal é preservado em batch_status. Os arquivos privados de auditoria, plano e recibos permanecem no laboratório; somente o resumo e logs de testes são distribuídos como evidências desta rodada.

Limites: ainda não há atualização remota assinada nem descoberta automática de aplicações. A primeira confiança SSH/Agent/broker exige conferência pelo operador. A recuperação usa o mesmo bloqueio de lote das operações existentes e não altera máquinas cuja decisão foi apenas observar. Um novo plano usa outro diretório de operação, preservando o histórico anterior e as mesmas identidades.
