# Validação de contribuições declarativas

Rodada histórica 1.0.0. A migração 1.1.0 persistente está em [RESULTADOS-PERSISTENCIA.md](RESULTADOS-PERSISTENCIA.md).

Rodada de 19 de novembro de 2026, no laboratório reutilizável com Ubuntu 22.04, Ubuntu 24.04 e Debian 13. Controller no host, Agents e brokers nas VMs, identidades e chaves de host preservadas.

## Suíte e validações locais

Python 3.10, 3.12 e 3.13: 1370 testes aprovados e um ignorado em cada ambiente. O workflow passou pelo actionlint. O validador de homologação verificou os cinco controles do catálogo, incluindo as três contribuições novas, com assinaturas e cobertura real das versões declaradas.

Os três commits de contribuição de hardening contêm somente um JSON cada: SG-03-KPTR, SG-03-FIFOS e SG-03-SUID-DUMPS. As melhorias genéricas de contribuição, diagnóstico, planejamento e laboratório ficam em commits de manutenção separados.

## Medição Lynis

| Sistema | Baseline nativa | KPTR isolado | Conjunto das três contribuições |
| --- | ---: | ---: | ---: |
| Ubuntu 22.04 | 66 | 66 | 67 |
| Ubuntu 24.04 | 67 | 68 | 68 |
| Debian 13 | 66 | 67 | 67 |

Lynis 3.1.6, fonte e perfil constantes, sem reduzir os valores da baseline para divulgar aumento do índice. O conjunto reutiliza a coleta original da primeira rodada, com verificação de arquivos, identidade, boot e restauração anterior. Não foram detectados novos avisos, novas sugestões ou perda de cobertura nessas comparações. Os valores após rollback foram confirmados por recibos, sem nova auditoria integral desse estado. Os arquivos do auditor têm hashes; não são uma atestação de execução assinada pelo broker.

O [resumo de máquina](../controls/benchmarks/contributed-sysctl.json) identifica os arquivos e o checksum do artefato de evidências. O [caso detalhado](../hardening/CONTRIBUICOES.md) registra as limitações e a correção do coletor inicial.

## Aceitação real

Cada um dos três controles novos passou por aplicação, repetição com nova autorização, rejeição de replay, rejeição de assinatura adulterada e recuperação local nas três VMs. A aceitação usa um valor inicial diferente do desejado nas VMs descartáveis; esses valores não são utilizados para divulgar ganho de índice.

O controle SUID-DUMPS, cujo valor desejado é zero, passou pelos cenários de grupo. Uma alteração externa após o plano foi preservada, sem aplicação ou rollback, com a outra VM na fila. Uma falha HTTP após aplicação na piloto pausou o lote e restaurou o parâmetro, mantendo a outra VM sem alteração. O lote de sucesso, a repetição e a reconciliação de recuperação local passaram. A amostra de auditoria girou entre as máquinas do grupo.

Cada controle novo passou pela fixture HTTP/SQLite nas duas VMs Ubuntu: respostas HTTP, registro no banco, integridade SQLite e PIDs foram preservados durante aplicação e recuperação. Isso não homologa as aplicações de clientes, em especial dependências de símbolos do kernel, dumps e FIFOs.

Com SUID-DUMPS, a interrupção do broker imediatamente após escrever no kernel deixou preparing no journal. A recuperação local funcionou com a declaração removida do catálogo instalado. Nas três VMs, os executores comum e legado recusaram propriedade concorrente do mesmo recurso. Após reinicializar Ubuntu 22.04, o broker recusou restaurar um backup do boot anterior.

O leitor de configurações apontou kernel.kptr_restrict=1 no arquivo de configuração dos dois Ubuntus. O controle aplica 2 apenas em runtime. A divergência foi documentada para revisão; nenhum arquivo persistente foi reescrito automaticamente.

## Estado para retomada

Os discos, identidades e journals permanecem no estado privado do laboratório. O ZIP contém código, documentação, testes e recibos públicos. Não contém discos ou chaves privadas do laboratório. A instalação final é conferida pelo mesmo pacote distribuído. O laboratório é desligado normalmente e recebe um checkpoint após essa conferência.

A execução real no GitHub, suas regras de revisão e as chaves oficiais de release dependem da configuração do repositório pelo proprietário.
