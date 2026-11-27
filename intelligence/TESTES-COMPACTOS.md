# Testes com contexto compacto — experimento de 20/11/2026

O executor guardian-test.py preserva logs e JUnit completos em disco e devolve um resumo pequeno. A seleção é curada para application_probe.py e operator_flow.py; todo arquivo desconhecido, escopo vazio ou opção --full executa a suíte inteira. Verificações de política assinada, recibos e isolamento permanecem em todas as seleções reduzidas. Não há cache de aprovação nem descarte de testes do projeto.

```bash
python guardian-test.py --changed --base HEAD --output /tmp/guardian-rodada-001
python guardian-test.py --full --output /tmp/guardian-release-001
```

Use --base com a revisão adequada para incluir alterações já commitadas. --file é um escopo explícito para experimentos, não uma descoberta completa de mudanças. O comando termina com saída zero somente se pytest terminar sem falhas/erros e houver testes aprovados. Skips são informados separadamente e não representam cobertura executada. Falhas de coleta ou execução não são classificadas automaticamente como defeitos de produto: o resumo usa failed_or_inconclusive e mantém diagnóstico em disco.

## Resultados medidos

| Cenário | Suíte completa: coletados | Seleção: coletados | Falhas funcionais iguais | Log completo → resumo selecionado (bytes UTF-8) |
|---|---:|---:|---|---:|
| Sem defeito no probe | 1.414 | 73 | Sim, nenhuma | 1.632 → 207 |
| Regressão de tipo JSON | 1.414 | 73 | Sim | 3.062 → 232 |
| Permissão de credenciais ignorada | 1.414 | 73 | Sim | 3.889 → 234 |
| Aprovação de plano ignorada | 1.414 | 44 | Sim | 2.412 → 227 |
| Arquivo sem mapeamento | 1.414 | 1.414 | Sim | 6.770 → 229 |

O caso limpo teve 1.412 aprovações e dois conjuntos não executados na suíte completa. As seleções coletaram 94,84% e 96,89% menos testes nos arquivos conhecidos. O tempo observado caiu de cerca de oito segundos para 0,8–1,7 segundo nesses casos, em uma rodada por perfil. Não é um benchmark estatístico de desempenho. O fallback completo permaneceu em aproximadamente oito segundos.

Os quatro defeitos foram introduzidos apenas em cópias isoladas, sem alterar o projeto ativo, suas VMs ou mecanismos de segurança. Comparou-se o conjunto de testes funcionais que falharam em cada perfil; o teste de documentação desatualizada foi excluído desse critério para não contar detecção indireta como cobertura funcional. No caso sem mapeamento, cinco testes funcionais falharam nos dois perfis. As cópias mutantes foram removidas após o experimento; o script de reprodução e todos os logs foram preservados.

A redução de saída foi de 87,32% a 96,62% em bytes. Isso combina duas medidas distintas: selecionar testes e resumir a saída. Inclusive a execução completa pode fornecer somente um resumo. Os detalhes das falhas custam contexto adicional quando solicitados e não foram contabilizados como conversa completa de diagnóstico.

Não foi possível contar tokens com o tokenizer o200k_base: o download dos dados foi bloqueado pelo proxy (403). Bytes não são tokens e não comprovam redução equivalente de custo ou consumo total de IA. Este experimento também não demonstra equivalência de cobertura para defeitos arbitrários; quatro defeitos são uma amostra pequena. Nenhum teste deve ser eliminado com base nesses números.

## Política de qualidade

Use seleção durante alterações locais nos arquivos mapeados. Antes de empacotar execute a regressão completa, documentação e demais gates existentes. Instalação, operações privilegiadas, persistência e recuperação continuam exigindo os ensaios em VM correspondentes. Este trabalho não repetiu homologações de reboot e API/PostgreSQL nem substitui suas evidências.

Reproduzir: `python lab/test_context_benchmark.py --output /caminho/fora/do/repositorio/rodada-nova`. Use o ambiente de testes do Guardian. As rotas precisam de revisão quando responsabilidades mudarem; testes de roteamento garantem fallback para escopo desconhecido e presença dos gates de segurança, mas não descobrem todas as dependências possíveis.
