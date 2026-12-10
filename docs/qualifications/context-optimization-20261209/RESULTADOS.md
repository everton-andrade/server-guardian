# Otimização de contexto e execução — 09/12/2026

Versão local 0.4.0-dev.3. Mudanças nas ferramentas de manutenção, catálogo SaaS e documentação. Não altera criptografia, broker, rollback ou controles de hardening. Nenhuma VM foi criada/iniciada e nenhuma homologação GUI foi executada.

## Resultado observado

| Bateria | Passaram | Falharam | Ignorados | Tempo do executor |
|---|---:|---:|---:|---:|
| Ferramentas de contexto, seleção e estado | 25 | 0 | 0 | 0,25 s de pytest |
| SaaS pelo wrapper unificado, incluindo guards obrigatórios | 70 | 0 | 0 | 7,577 s |
| Regressão completa pelo mesmo executor | 1.787 | 0 | 3 | 23,225 s |

As duas últimas execuções têm o mesmo fingerprint de código, Python e interpretador (Python 3.12 no ambiente de testes). Os 25 testes iniciais também estão incluídos na regressão completa. Os três skips devem continuar visíveis: passar no pytest não equivale à homologação em Debian físico, reinício, rede ou GUI. As evidências nativas anteriores continuam vinculadas às versões originais.

## O que ficou menor

| Artefato medido | Bytes UTF-8 |
|---|---:|
| Todo Python conhecido pelo Git, incluindo arquivos não relacionados ao SaaS | 2.414.043 |
| Contexto SaaS com fontes e dependências transitivas | 85.020 |
| Índice SaaS sem fontes | 5.560 |
| Log da regressão completa | 2.033 |
| Resumo de console da regressão completa | 185 |
| Log da bateria SaaS | 99 |
| Resumo de console da bateria SaaS | 186 |

O resumo da regressão completa usa aproximadamente 91% menos bytes que seu log. No teste curto ele é maior que o log; não há economia universal. O arquivo detalhado summary.json contém mais metadados e não deve ser enviado inteiro ao contexto quando o resumo basta. Logs e JUnit completos permanecem disponíveis para investigar falhas.

Índice não substitui leitura do código necessário. A comparação com todo o Python é uma referência de tamanho, não economia comprovada de uma tarefa real. O catálogo é curado; arquivo desconhecido cai na suíte completa. Uma bateria manual é um escopo escolhido, não descoberta automática de todas as dependências.

## Limites de medição

Não foi possível baixar o vocabulário o200k_base neste ambiente (URLError). Tokens estão nulos em metrics.json; não houve conversão estimada de bytes. Não se mediu consumo total da conversa, faturamento, contexto oculto, tentativas ou raciocínio. Seleção verde mais suíte verde não prova cobertura equivalente para defeitos arbitrários.

O estado curto reconfere hashes locais e contagens do JUnit, e acusa diferenças de código ou perda/alteração dos logs. Isso não é atestado independente nem cache de aprovação. Todos os comandos de teste continuam executando pytest.

## Reproduzir

Na raiz do repositório, com as dependências de desenvolvimento instaladas:

```bash
python3 tools/saas_checks.py block --output /tmp/guardian-saas-novo
python3 guardian-test.py --full --output /tmp/guardian-full-novo
python3 guardian-dev.py economia --component saas-cli --summary /tmp/guardian-saas-novo/summary.json --summary /tmp/guardian-full-novo/summary.json --output /tmp/guardian-metricas.json
python3 guardian-dev.py estado --refresh --summary /tmp/guardian-saas-novo/summary.json --summary /tmp/guardian-full-novo/summary.json
```

Cada diretório de testes deve ser novo. Tiktoken é opcional; download do vocabulário só com --download-tokenizer. Veja ../../OTIMIZACAO-CONTEXTO.md para contexto por componente e limites.
