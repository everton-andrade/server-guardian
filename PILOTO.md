# Piloto assistido — começar a receber feedback

Esta é uma versão piloto, com nome provisório. O objetivo é observar pessoas reais usando o fluxo atual. Não é a versão comercial completa, instalação automática em qualquer servidor ou garantia de segurança máxima.

## Quem convidar primeiro

Três a cinco pessoas que administram ou contratam administração de servidores e possam usar uma VM Ubuntu Server24.04 descartável, com acesso ao console. Preparação acompanhada pelo responsável pelo projeto; primeiro teste fora de produção. Não é necessário contratar serviço externo para registrar feedback.

## Preparação do responsável

1. Usar o código deste pacote. Seguir INICIO-RAPIDO.md para instalar o Controller, preparar o Agent/broker e verificar identidades/SSH. A instalação inicial ainda exige acompanhamento técnico.
2. Preparar grupo, conexão e usuário do painel conforme docs/UI-CLIENTE.md e hardening/OPERACAO.md. Criar uma senha própria; nenhum login padrão é distribuído.
3. Confirmar que auditoria e relatório funcionam antes de convidar o participante. Em outra máquina, utilizar somente um acesso remoto já configurado com segurança; o painel continua em loopback.
4. Informar quais recursos estão disponíveis. Hoje são cinco controles catalogados, organizados em blocos. Senhas, SSH, firewall e outros experimentos não são liberados pelo painel. Não anunciar esses itens como funções prontas.

## Roteiro do participante — aproximadamente10minutos

Abra o painel e entre com o usuário preparado para você. Tente localizar sua máquina, identificar uma pendência, auditar o grupo e abrir o relatório HTML. Escolha uma melhoria disponível e explique, com suas palavras, o que mudaria e quem seria afetado. Revise o plano. Aplicar é opcional e somente na VM de teste, acompanhado e com recuperação disponível; leitura e revisão já produzem feedback útil.

Ao terminar, clique em **Conte sua experiência**. Escolha a tarefa, informe se concluiu sozinho, com ajuda ou não concluiu, dê uma nota de facilidade e descreva dúvida, utilidade e prioridade. Não inclua senhas, chaves, dados de clientes ou outros segredos. O consentimento para armazenamento local precisa ser marcado explicitamente.

## Coleta de feedback

As respostas ficam no mesmo banco SQLite privado da autenticação, em tabela separada. Não são associados nome da conta, IP, email ou token ao documento de feedback. Isso não garante anonimato se a própria pessoa se identificar no texto. Não há envio automático nem serviço de telemetria.

Participantes autenticados podem registrar respostas. Somente o operador vê as respostas agregadas e pode exportar pelo link **Exportar JSON** em /feedback. Revise os textos antes de compartilhar voluntariamente com o responsável pelo produto. O limite local é de1.000 respostas e300caracteres por comentário. O operador deve definir retenção e remoção dos dados conforme a necessidade do piloto.

## Como decidir o próximo trabalho

Anote onde cada pessoa pediu ajuda. Priorize bloqueios que impedem a primeira auditoria, entendimento incorreto do impacto e falhas de recuperação. Depois, pedidos recorrentes de melhoria. Metas para o próximo ciclo: menos assistência na instalação e conclusão da primeira auditoria sem orientação; são metas, não resultados já medidos.

## Mensagem de convite sugerida

“Estou testando uma ferramenta para orientar melhorias de segurança em servidores Ubuntu. Procuro pessoas para um teste acompanhado em uma VM de laboratório. Quero observar se o painel é fácil de entender e onde você fica em dúvida. O piloto não promete proteção completa e não exige mudanças em produção. Você teria interesse em participar?”

A mensagem é apenas um rascunho; o programa não envia convites. O código e os artefatos de teste ficam no GitHub, conforme o [guia de testes](TESTAR.md). Uma distribuição comercial continua sendo uma etapa própria.
