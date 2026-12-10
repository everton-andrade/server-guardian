# Cobrança e preparação de réplicas — 0.4.0-dev.9

**Validação local aprovada. Integrações bancária e fiscal reais não ativadas. Nenhum commit ou push.**

## Entregas

- Commerce: contrato mensal por cliente, centavos/BRL e limite declarado; calendário mensal com dia âncora, tolerância de sete dias e consulta comercial do retorno ao gratuito.
- Worker explícito com chave por período, trava contra concorrência, consulta do provedor, validação de valor/moeda/referência, reconciliação de conexão incerta e repetição de emissão simulada sem duplicata.
- Autenticação de contas existente reutilizada. Operações financeiras e worker exigem administrador da plataforma; administrador de cliente consulta apenas a própria organização. Estado Commerce privado e separado do banco de contas.
- Fiscal: configuração ausente permanece visível. Modo simulado precisa ser escolhido explicitamente e sempre informa `fiscal_validity=false`. Referências começam com `SEM-VALIDADE-FISCAL-`. Nenhum documento é apresentado como NFS-e autorizada.
- Labs: plano representativo Debian 13 amd64, aprovação explícita de pacotes/serviços, hash da imagem base, novo identificador cloud-init, overlay QCOW2 e seed ISO. Não copia dados ou identidade Agent do cliente e não inicia VM.
- APIs/CLI por empresa, regras de importação, baterias menores, contratos de contexto e documentação atualizados. Portas entre empresas: 71 declaradas/observadas; 181 cápsulas seladas preservadas.

## Evidências

| Verificação | Resultado |
|---|---|
| Regressão completa | 1.959 aprovados, 3 ignorados, nenhuma falha |
| Incremento Commerce com guards | 332 aprovados |
| Incremento Labs com guards | 82 aprovados |
| Demonstração CLI | 7 verificações em Python 3.12 e 3.13 |
| Overlay e ISO com ferramentas reais | 6 verificações |

A demonstração usa contas e SQLite reais em estado temporário, com simulador local de provedor. Cobre pagamento ainda pendente, confirmação, calendário, duplicação, documento sem validade fiscal, cancelamento de renovação e expiração. Testes adicionais cobrem acesso cruzado, concorrência, timeout após aceite do provedor, repetição fiscal e pagamento tardio sem ampliar o período errado.

O ensaio de arquivos usa qemu-img 10.0.13 e genisoimage reais, com imagem vazia de 32 MiB. Verifica overlay/backing, integridade QCOW2, ISO9660, base inalterada e identificador novo. Não contém Debian nem inicia convidado. Arquivos temporários do ensaio foram removidos; nenhuma VM foi adicionada à bancada.

## O que falta para produção

O proprietário informou não possuir CNPJ ou provedor e estar em Santo André/SP. Não é possível declarar cobrança real ou emissão fiscal concluídas com essa configuração. É necessário verificar um provedor elegível para sua situação, contratar/configurar a conta e executar seus testes oficiais. Transferência entre contas próprias não substitui teste de integração e depende das regras do provedor.

A situação fiscal do prestador, modalidade de emissão aplicável, cadastro municipal, serviço e tributação precisam ser validados com contador/município. Nenhum código fiscal foi inventado. Credenciais/certificados ficam fora do código e do chat.

Também permanecem pendentes integração real com quotas/planos, checkout, pagamentos estornados/reembolsados, cancelamento bancário, emissão/cancelamento/substituição de NFS-e, worker de produção e backup/restauração/reconciliação do ledger no piloto. O estado comercial simulado não concede autorização operacional nem substitui SG08. Nenhum hardening é desfeito por cobrança.

Para réplicas, ainda faltam boot de imagem Debian limpa, acesso seguro, confirmação das versões reais, resultado cloud-init, kernel, saúde das aplicações, persistência e rollback dentro do convidado. Não há promessa de clone exato ou garantia de produção a partir de um perfil.

## Experimentar

```bash
python3 -m companies.commerce billing demo
python3 -m companies.labs replica --help
python3 guardian-holding.py check
```

Leia `docs/saas/COBRANCA-E-REPLICAS.md` para API, preparação, cancelamento, limites e próximos passos. Consulte `resultado.json` para leitura por máquina e `evidencias/` para logs completos.
