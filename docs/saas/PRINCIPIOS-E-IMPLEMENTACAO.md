# Princípios do SaaS — decisões aprovadas

Todas as recomendações A das perguntas 1–24 foram escolhidas. A cobrança será mensal por cliente, com limite de máquinas. Este documento e o contrato JSON consolidam as regras. O bloco de contas/organizações já tem implementação CLI local; o SaaS completo não está implantado. Isso não constitui assinatura ativa nem autorização para modificar máquinas.

O desenvolvimento permanece em Debian 13 GUI/CLI. Ubuntu está preservado e pausado. Não iniciar VMs para executar este plano.

## Decisões

| Pergunta | Regra aprovada |
|---|---|
| 01 | Bloquear novos cadastros pagos ao atingir o limite; oferecer mudança de plano. |
| 02 | 14 dias sem cartão; retorno ao gratuito quando terminar. |
| 03 | Pix com confirmação manual pelo responsável do serviço. |
| 04 | Autorizações de controles por grupo de máquinas. |
| 05 | Controle novo ou impacto alterado exige nova autorização. |
| 06 | Executar na janela definida pelo cliente. |
| 07 | Continuar rotinas locais previamente autorizadas e sincronizar depois. |
| 08 | Tentar rollback previsto, pausar o bloco afetado e avisar; tornar falha do rollback explícita. |
| 09 | Começar por uma máquina de teste e avançar em pequenos lotes. |
| 10 | Avisar durante sete dias de tolerância; depois retornar ao gratuito. |
| 11 | Máquina cadastrada ocupa vaga mesmo desligada. |
| 12 | Transferir vaga revogando o vínculo antigo; manter históricos separados. |
| 13 | Clones precisam de identidade própria e outra vaga se ambos forem usados. |
| 14 | Exigir autorização específica para reinício e janela própria. |
| 15 | Guardar relatórios detalhados por 30 dias, com exportação. |
| 16 | Enviar inventário necessário, resultados, estados e evidências selecionadas; logs completos locais por padrão. |
| 17 | Comunicar retorno ao gratuito na próxima conexão, sem desligar máquinas nem desfazer proteção. |
| 18 | Um plano pago no piloto, com limite combinado por cliente. |
| 19 | Cliente indica a máquina de teste de cada grupo. |
| 20 | Avançar após verificações de saúde e período de observação configurado pelo cliente. |
| 21 | Solicitações têm prazo de validade; revalidar autorização, estado, plano e janela ao reconectar. |
| 22 | Correções compatíveis automáticas na janela autorizada; mudanças maiores exigem aprovação, com verificação e recuperação. |
| 23 | Administrador, operador e leitor. |
| 24 | Painel e e-mail para falhas, indisponibilidade e cobrança. |

## Comportamento e limites das permissões

O SaaS acompanha organizações e solicita operações ao Controller do cliente. O Controller inicia a conexão de saída e continua verificando localmente as identidades, autorizações, edição/plano conhecido, validade da solicitação, estado e janela. O broker mantém a decisão privilegiada local. Reutilizar os mecanismos existentes; não substituir criptografia, proteção contra replay, evidências ou rollback.

Administrador do cliente administra usuários, grupos, aprovações e contrato da própria organização. Operador pode acompanhar e executar dentro das autorizações concedidas, sem ampliar a própria permissão. Leitor consulta e exporta apenas informações autorizadas. Confirmar um Pix recebido e conceder um plano pago são atribuições do responsável pelo serviço; o cliente não pode se declarar pago. Administração da plataforma deve ser separada da administração da organização.

Uma autorização é vinculada ao controle e ao seu efeito aprovado. Alterar parâmetros, efeito ou risco exige nova aprovação mesmo que a atualização se apresente como correção pequena. Atualizações automáticas exigem origem e integridade verificadas, compatibilidade e recuperação; o número da versão sozinho não prova segurança. Atualização de programa não autoriza novos controles nem reinícios.

## Cobrança e operação offline

O plano gratuito continua permitindo instalações locais em várias máquinas, com menos controles. O limite contratado refere-se às máquinas cadastradas no serviço pago. Não inserir máquinas automaticamente em um plano mais caro nem gerar cobrança excedente surpresa.

Após o teste de 14 dias ou o vencimento acrescido de sete dias de tolerância, o servidor central retorna a conta ao gratuito. O cliente recebe essa mudança na próxima conexão. Enquanto estiver offline, o Controller pode continuar rotinas já autorizadas conforme o último estado conhecido. Essa escolha prioriza a continuidade e não garante bloqueio imediato de funções pagas em máquinas desconectadas.

Ao reconectar, sincronizar o plano antes de iniciar solicitações pagas pendentes. Solicitações vencidas ou incompatíveis com a nova autorização, plano, estado ou janela não executam. Não desfazer hardening por cobrança. Consulta dos resultados locais e recuperação/rollback de segurança permanecem disponíveis. Revogação de uma máquina desligada passa a ser conhecida por ela na próxima conexão; não prometer revogação remota instantânea sem conectividade.

Pagamento confirmado deve atualizar o plano uma única vez, registrar quem confirmou e preservar o histórico financeiro. Valores, moeda, limite, calendário e vencimentos precisam ser explícitos no contrato de cada cliente. Não usar uma duração fixa de 30 dias como substituta silenciosa de todos os meses.

## Segurança de grupos e recuperação

O cliente escolhe a máquina de teste por grupo, as verificações de saúde, a observação e o tamanho dos lotes. Sem esses parâmetros, não iniciar distribuição automática. O sucesso do comando isolado não libera o restante do grupo. Falha na máquina inicial impede a promoção. Falha posterior pausa o bloco afetado; a progressão não pode ignorar um rollback incompleto.

Reinício tem aprovação e janela próprias. O serviço não deve cortar energia nem reiniciar um computador apenas porque foi autorizado a alterar um controle. Resultados de operações precisam distinguir solicitado, aguardando aprovação, agendado, executando, observando, aprovado, falhou, rollback em andamento, restaurado e recuperação pendente.

Substituições revogam o vínculo anterior e preservam histórico. Clones precisam de novo vínculo e identidade; não inferir identidade somente por IP ou nome. Tentativas duplicadas de cadastro, pagamento ou operação não devem duplicar vagas, cobranças ou efeitos. Uma organização nunca pode consultar ou comandar máquinas de outra, inclusive alterando IDs em URLs, arquivos exportados ou mensagens.

## Dados e avisos

Guardar relatórios detalhados por 30 dias e oferecer exportação. Esse prazo não autoriza apagar chaves, backups locais, dados financeiros ou evidências necessárias a uma recuperação em andamento. Definir políticas próprias para esses dados antes da operação comercial.

Enviar apenas dados necessários e evidências selecionadas. Logs completos ficam locais por padrão. Fila de avisos deve tratar repetições e falhas de entrega; e-mail precisa de provedor e credenciais configurados. O painel deve mostrar pendências mesmo quando o e-mail não foi entregue. Nenhuma mensagem real foi enviada durante esta especificação.

## Piloto no servidor caseiro

A referência informada é i3, 4 GB de RAM e aproximadamente 50 Mbps de upload. Usar uma implantação pequena em Debian CLI, com poucos processos e retenção limitada. Auditorias e hardening executam nos equipamentos dos clientes. Não hospedar VMs de teste nesse servidor por padrão. Quantidade de clientes suportada ainda não foi medida; também faltam informações sobre disco, disponibilidade e conectividade externa.

Antes de clientes reais: HTTPS, autenticação, isolamento de organizações, backups em outro local e recuperação testada. Reaproveitar o painel e as bibliotecas existentes após verificar seus limites. Um painel local ou testes de API de referência não comprovam isolamento SaaS.

## Ordem de implementação e critérios de conclusão

| Bloco | Entrega | Critério mínimo |
|---|---|---|
| 1 | Organizações, usuários e permissões | Testes de acesso cruzado negado, sessões e recuperação de conta; banco persistente |
| 2 | Convites, máquinas e vagas | Convites temporários de uso único; concorrência não ultrapassa limite; substituição revoga vínculo e preserva histórico |
| 3 | Teste, plano gratuito e Pix manual | Datas de fronteira e confirmações repetidas corretas; cliente não confirma o próprio pagamento; proteção e recuperação locais preservadas |
| 4 | Sincronização de saída e fila durável | Reconexão, duplicatas, expiração, mudança de plano e autorizações revalidadas; dados isolados por cliente |
| 5 | Aprovações por grupo e janelas | Mudança de impacto exige nova aprovação; reinício separado; fuso e mudanças de horário tratados |
| 6 | Máquina inicial, lotes e recuperação | Observação antes da promoção, falha interrompe avanço, rollback verificado e recuperação incompleta explícita |
| 7 | Atualizações verificadas | Correção compatível e mudança maior diferenciadas; identidades e dados preservados; recuperação testada |
| 8 | Relatórios, exportação e avisos | Retenção de 30 dias, exportação isolada, tentativas de e-mail sem duplicação e falhas visíveis |
| 9 | Operação do piloto | Backup/restauração, indisponibilidade do servidor e carga medidas em ambiente adequado; começar com usuários convidados |

Cada bloco deve entregar implementação, testes e documentação antes de ser marcado concluído. Não registrar testes unitários como homologação em computador real. Não retomar campanhas Ubuntu nem alterar os resultados históricos para tornar um gate verde. Uma política de release exclusiva Debian deve ter escopo e evidências próprios.

## Situação desta entrega

Concluídos: decisões, contrato JSON e implementação/validação local do bloco 1 pelo CLI. Consulte [o guia](CLI.md) e [os resultados](../qualifications/saas-cli-20261204/RESULTADOS.md). A evidência é do ambiente Debian 13 userland/container; GUI e piloto externo, com MFA e configuração de servidor, permanecem pendentes. Os blocos 2–9 continuam por implementar. Não há cobrança, e-mails ou novos comandos remotos em operação.

Toda implementação começa pelo CLI. Usar baterias pequenas durante cada incremento, integrar o bloco e só depois executar regressão completa. Nenhuma GUI deve ser iniciada antes de o escopo CLI correspondente estar homologado.
