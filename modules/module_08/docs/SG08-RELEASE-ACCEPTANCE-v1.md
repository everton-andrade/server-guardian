# SG08 — Bloco 08: Homologação de integração simulada (v1)

## Escopo comprovado

- Suite completa dos Blocos 01–07 e 20 testes adicionais de aceitação.
- Testes de licença válida, adulterada, não vigente e expirada.
- Testes de ativação ausente ou destinada a outra instalação.
- Testes de recursos não contratados, limite de servidores, falta de lista de revogação, renovação e revogação (incluídos na regressão dos blocos anteriores).
- Respostas estruturadas: `operation_permitted` permanece `False`, inclusive para `eligible`.
- Nenhuma alteração nos módulos 00–07 e nenhum comando privilegiado.

## Limites da evidência

O teste `test_recovery_not_gated_by_entitlement` demonstra somente que a API comercial não gerencia nem executa rollback ou recuperação. **Não prova** que a recuperação real do Módulo 00 continue funcional após integração. Para a homologação operacional, executar cenários de rollback, recuperação e exportação de evidências diretamente no Controller com licença ausente ou expirada; esta integração ainda não foi realizada.

A ausência de rede foi projetada no código mas estes testes não isolam a máquina por namespace/firewall. Um teste de laboratório com rede indisponível ainda é requisito de release.

**BLOQUEADORES PARA VENDA / SG08_RELEASE=PASS:**
1. Emissor administrativo privado com provisionamento, assinatura e custódia de chaves reais.
2. Integração do controle comercial no ingresso de novas operações, com validação das rotas de recuperação do Módulo 00.
3. Definição e execução de homologação da edição Community (controles seguros definidos pelo Módulo 03).
4. Testes de execução no alvo suportado e instalação real (Ubuntu 22.04/24.04, Debian 12/13), incluindo ausência de rede, e tratamento operacional de atualização e transferência.
5. Revisão de licenças de terceiros, termos comerciais, suporte, privacidade e formalização fiscal antes da primeira venda.
6. Definição de distribuição autenticada de novas listas de revogação e recuperação de estado local.

**Resultado possível neste incremento:** `SG08_BLOCK08_TESTS=PASS` quando a bateria for aprovada no ambiente do cliente.

**Resultado que NÃO deve ser declarado:** `SG08_RELEASE=PASS` ou produto pronto para venda.
