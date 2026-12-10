# Próximo bloco planejado — pessoas e treinamento contínuo

Registrado em 10/12/2026 por solicitação do proprietário. As etapas 1–7 do MVP local foram implementadas na dev.7: [guia de uso e limites](TREINAMENTO.md). O piloto real da etapa 8 continua dependendo de infraestrutura e autorização específicas. As treze camadas são o roteiro de evolução; não foram todas automatizadas por este bloco. Este documento não autoriza envio a pessoas reais, cadastro em provedores ou ativação de campanhas externas.

## Objetivo e preferência do proprietário

Transformar a proteção das pessoas em recursos SaaS que possam ser demonstrados e medidos, priorizando simulações periódicas de phishing e exercícios de resposta a alertas. Mostrar evolução de comportamento, capacidade de resposta e falhas dos processos; quantidade de mensagens ou cliques isolados não comprova segurança.

Preservar a mensalidade por cliente com limite de máquinas já escolhida. O limite de participantes/envios de treinamento é uma decisão comercial adicional, ainda não aprovada. Não substituir a política de cobrança existente silenciosamente.

## Treze camadas a manter no roteiro

| Camada | Recurso SaaS possível | Limite |
|---|---|---|
| Liderança e responsabilidades | Responsáveis por sistemas, aprovações, tarefas e histórico de decisões | Cadastro não comprova governança efetiva |
| Contratação e integração | Checklist de admissão, aceite de orientações e acessos iniciais | Não realizar investigação de pessoas automaticamente |
| Identidade e autenticação | Inventário de contas, revisão e evidências de MFA quando houver integração | Não inferir MFA a partir de uma porta SSH ou prometer controle de todos os provedores |
| Privilégios e separação de funções | Campanhas de revisão, expiração e dupla aprovação | Permissões efetivas dependem do sistema integrado |
| Educação por função | Conteúdo curto por área, questionário e reforço associado ao exercício | Concluir um vídeo não prova mudança de comportamento |
| Processos contra engenharia social | Phishing autorizado e exercícios de confirmação independente | Não coletar credenciais, executar anexos ou realizar pagamentos |
| Ferramentas e padrões seguros | Orientações, configurações observáveis e plano de correção | Integrações de navegador, e-mail e identidade precisam de contratos próprios |
| Cultura de comunicação | Canal de relato, feedback e acompanhamento de resposta | Evitar exposição, competição punitiva ou ranking público individual |
| Informação e ambiente de trabalho | Checklists de trabalho remoto, descarte e dispositivos | Checklist não é inspeção física nem prevenção completa de vazamento |
| Terceiros | Responsáveis, prazo de acesso, revisões e tarefas de encerramento | Contratos e obrigações exigem análise humana |
| Mudança de função e desligamento | Fluxo de revogação com prazos e comprovação por integração | Sem integração, registrar tarefa pendente, sem declarar acesso revogado |
| Resposta e recuperação | Exercícios, responsável de plantão, roteiro e ensaio de restauração | Exercício não comprova recuperação de toda aplicação real |
| Avaliação contínua | Comparação com referência, tendências e relatório HTML/JSON | Dados incompletos e amostras pequenas precisam aparecer no relatório |

Referências de orientação: ISO/IEC 27001, Anexo A seção 6; NIST CSF 2.0; NIST SP 800-50 Rev. 1; James Reason, “Human error: models and management”. Esta organização em treze camadas é uma síntese de projeto, não uma taxonomia oficial nem alegação de certificação.

## MVP recomendado: treinamento com evidências

1. Cadastro de participantes e grupos por organização, com papéis e limites próprios; o identificador de pessoa não deve ser tratado como uma máquina.
2. Campanha com objetivo, modelo revisado, público, remetente, janela, frequência e aprovação explícita do administrador do cliente.
3. Prévia e envio de teste somente para caixas de laboratório, antes de habilitar qualquer destinatário real.
4. Fila de mensagens com limites, idempotência, expiração, tentativas controladas, pausa e cancelamento. Falha de envio deve aparecer como falha, sem ser tratada como entrega.
5. Link de exercício com token aleatório, limitado à campanha e ao participante, prazo e sem identidade pessoal exposta na URL. Não permitir redirecionamento arbitrário.
6. Página educativa sem coleta de senhas, tokens MFA, arquivos ou dados financeiros. Uma ação inofensiva pode indicar intenção; não usar formulário real de credenciais.
7. Canal “reportar suspeita”, protocolo de atendimento e feedback. Começar com canal simples da campanha; botão de denúncia dentro do Gmail/Outlook fica para integração posterior.
8. Exercícios de alerta e resposta com roteiro e classificação própria, separados dos incidentes de produção. Somente equipe autorizada prepara o cenário; o sistema nunca inventa uma invasão real na telemetria.
9. Microtreinamento de dois a cinco minutos e nova avaliação, com conteúdo por função.
10. Relatório HTML para o cliente e JSON para automação: entrega observada, interação humana confirmada, relatos, tempo de resposta, reforço e evolução entre campanhas comparáveis.

Começar com uma campanha mensal por participante e exercícios trimestrais de resposta, como proposta configurável a aprovar. Horários de trabalho, pausas e limites por cliente devem existir. Não agendar ou enviar nada apenas com base neste documento.

## Medição confiável

- Separar fila, aceitação pelo SMTP/provedor, entrega confirmada quando disponível, bounce, acesso automático e interação humana confirmada.
- Scanners de e-mail e pré-carregamento podem visitar links. Um GET isolado não deve contar automaticamente como falha de uma pessoa; registrar interação não classificada até haver evidência suficiente. Excluir pixels de abertura do MVP.
- Medir principalmente taxa de relato, tempo até o relato e atendimento, repetição de comportamento e conclusão do reforço. A taxa de clique é somente um indicador, com denominador e critérios explícitos.
- Relatórios da empresa devem priorizar agregados. Dados individuais ficam restritos aos papéis autorizados, com prazo de retenção, exportação/eliminação e trilha de acesso definidos.
- Comparar campanhas de dificuldade e contexto semelhantes. Não prometer porcentagem de redução de ataques com base em um único exercício.

## Limites operacionais dos exercícios

Usar somente organizações, domínios/remetentes verificados e destinatários aprovados pelo cliente. Prever programa de treinamento comunicado, finalidade e regras de privacidade, sem exigir revelar antecipadamente a data de cada exercício. Consentimento não deve ser presumido como a única base legal possível; as responsabilidades LGPD precisam ser definidas com o cliente.

Não capturar credenciais, utilizar anexos executáveis, alterar proteção de e-mail, pedir pagamentos ou simular crises pessoais, demissão e situações de pânico. Não se passar pela equipe real do Server Guardian para pedir instalação ou acesso privilegiado. O conteúdo e a infraestrutura devem limitar o uso ao treinamento autorizado.

Um “falso alerta” pertence à campanha e aos seus registros de exercício. O painel de produção e a equipe autorizada precisam distinguir simulação de incidente verdadeiro. Prever encerramento e explicação do exercício para participantes. Não reduzir a confiança nos alertas reais.

## Arquitetura e custo

Reutilizar autenticação, organizações, grupos e auditoria existentes, após análise dos contratos. Manter o módulo de treinamento separado do Agent/broker e de operações privilegiadas. Requerer instalação de Agent no computador de cada participante não é necessário para o MVP de e-mail/web.

Arquitetura inicial leve: serviço web de treinamento, persistência compatível com o SaaS atual, fila persistente e um worker com concorrência limitada. Não assumir que o servidor caseiro com 4 GB tenha alta disponibilidade ou capacidade ilimitada. Links de exercício e webhooks precisam de endpoint HTTPS alcançável; domínio, DNS, disponibilidade e entrega de e-mail são dependências reais de produção.

Prover adaptadores de envio: capturador local nos testes e SMTP/provedor autenticado em produção. Credenciais ficam privadas. SPF, DKIM, DMARC, limites do provedor e reputação do remetente precisam ser verificados. Não depender de envio direto do IP residencial, não prometer serviço de envio gratuito e não tentar contornar os filtros da empresa.

## Ordem de execução futura e aceitação

1. **Contrato e configuração:** modelo de participantes/campanhas/eventos, isolamento entre clientes, papéis, limites e estados. Demonstração: acesso cruzado negado e campanha não aprovada impedida de enviar.
2. **Ciclo CLI local:** criar, revisar e aprovar campanha; worker entrega ao capturador SMTP; página de exercício recebe interação e relato; HTML/JSON apresenta os fatos. Sem rede pública e sem e-mails reais.
3. **Confiabilidade:** repetição do worker sem duplicação, recuperação após reinício, cancelamento, expiração, falhas SMTP e limite de envios. Tratar o intervalo de resultado incerto: SMTP aceito antes de queda não permite garantir exatamente um envio sem apoio do provedor.
4. **Qualidade das métricas e privacidade:** simular scanner de links, impedir mistura entre clientes, testar visibilidade, retenção e exclusão. Resultado automático não deve ser atribuído indevidamente à pessoa.
5. **Exercício e reforço:** simulação identificada para operadores autorizados, relato, atendimento, explicação e nova avaliação. Incidentes reais continuam separados.
6. **Validação do bloco CLI:** bateria curta por incremento, regressão completa ao fechar, persistência/backup/restauração do estado próprio. Registrar limites; teste unitário não substitui piloto de entrega.
7. **Interface gráfica:** somente após fechar o CLI; configurar campanha em linguagem simples, mostrar prévia, aprovar, acompanhar e exportar.
8. **Piloto real restrito:** depende de autorização específica, organização/domínios/caixas aprovados, provedor configurado e política de privacidade/retenção definida. Executar com grupo pequeno antes de ofertar envio periódico.

Nenhum envio ou agendamento externo foi solicitado nesta rodada. Ubuntu permanece pausado. A homologação Debian GUI existente continua vinculada ao runtime dev.6; este planejamento não altera sua aprovação nem a estende ao novo módulo.

## Decisões ainda abertas

Local do serviço web e propriedade do domínio; provedor de envio e custo; limite de participantes/envios por plano; retenção e visibilidade individual; canal de relatos; modelos permitidos e regras de aprovação. Podem ser definidas antes do piloto, sem bloquear a construção futura do ciclo CLI local.
