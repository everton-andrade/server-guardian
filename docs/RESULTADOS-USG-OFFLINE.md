# Resultado — 14 entregas preparatórias USG

Escopo: preparação/importação offline. Não executamos USG audit/fix. Nenhuma correção de SO, nota CIS, ganho de Lynis ou homologação de benchmark real é alegado.

| Etapa | Entrega | Estado |
|---|---|---|
| 1 | Adaptador de preparação e comando permitido bloqueado | Concluída no escopo preparatório |
| 2 | Contrato versionado de proveniência | Concluída no escopo preparatório |
| 3 | Importação limitada XCCDF1.1/1.2 | Concluída no escopo preparatório |
| 4 | Fixture sintético identificado com nove resultados | Concluída no escopo preparatório |
| 5 | Armazenamento, histórico de seleção e comparação | Concluída no escopo preparatório |
| 6 | Relatórios HTML/JSON sem nota inventada | Concluída no escopo preparatório |
| 7 | Catálogo próprio com dez famílias | Concluída no escopo preparatório |
| 8 | Ordenação de dependências e bloqueio de conflitos/ciclos | Concluída no escopo preparatório |
| 9 | Contratos de correção com executores bloqueados | Concluída no escopo preparatório |
| 10 | Decisões de tailoring com justificativa, vínculo real pendente | Concluída no escopo preparatório |
| 11 | Portões de acesso/recuperação para futura execução | Concluída no escopo preparatório |
| 12 | CLI de preparação/importação/plano/recuperação de seleção | Concluída no escopo preparatório |
| 13 | Dezenove testes offline e regressão | Concluída no escopo preparatório |
| 14 | Workflow configurado, documentação e aceitação em overlayVM86 | Concluída no escopo preparatório |

## Validação

Python3.10,3.12,3.13:1464 aprovados,2 ignorados por versão. Dezenove testes específicos: XML inválido/DTD/entidades/limite/duplicata, resultados exatos, escopos incompatíveis, XSS, diretório privado, corrupção, aprovação alterada, dependências/ciclos, rollback de seleção e processo encerrado com transação não confirmada. As assinaturas e autorizações existentes não foram modificadas.

Dois ensaios completos em overlays da VM86: dois reboots em cada um, com persistência do relatório selecionado e recuperação da seleção anterior; SSH, readiness HTTP da API e SELECT1 PostgreSQL verificados. A versão final usa lab/usg_offline_acceptance.py. Não representa os sete testes completos de negócios HTTP/SQL nem rollback de hardening. Uma tentativa inicial parou por checagem HTTP antes da prontidão; permaneceu registrada, e o harness ganhou espera limitada antes das repetições. Nenhum serviço foi removido para fazer passar.

A imagem original teve SHA256 2889cfa6d5992faad1dee4b128cdf861bc1f7bb9c5aa378b306c3ec6c4eb3899 antes/depois e permaneceu parada enquanto cada overlay executava. As cópias compartilham identidade do laboratório e nunca foram executadas em paralelo. Os discos das cópias não fazem parte da distribuição. Índice86 é histórico, não nova medição.

## Portões que continuam pendentes

XML real Canonical, acesso Ubuntu Pro, versão/perfil/tailoring reais e qualificação de um executor autorizado de auditoria. O adaptador contém plano com deadline/lock requeridos, não runner privilegiado implementado. Não há exportador de tailoring operacional nem executores novos de correção. As famílias oferecem contratos e bloqueios; PAM, SSH, firewall, montagens e boot não foram alterados.

Hashes locais não autenticam autoria do scanner; imports são simulation ou imported_unverified. Rollback aqui reverte seleção de relatório, não configurações Ubuntu. SQLite não é banco da aplicação. A pipeline GitHub foi configurada; sucesso local não equivale a Actions aprovado nem à instalação de uma Release. Catálogo de cinco controles e25 experimentais preservado.
