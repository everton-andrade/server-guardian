# Última validação local

1.960 testes aprovados, 3 ignorados, nenhuma falha. A preparação do teste de restauração foi corrigida para permissões explícitas e exercitada com umask 022 e 077, preservando a recusa de diretórios inseguros no produto.

CI cotidiano: um job público padrão, Python 3.13, testes por impacto com fallback completo, cancelamento de execuções antigas, sem upload/cache ou banco PostgreSQL automático. Rotina completa e gates de entrega preservados separadamente. Nenhuma homologação nativa/reboot foi repetida nesta manutenção.

12 ZIPs históricos (67,7 MiB) e seus manifests foram preservados em arquivo local com hashes e retirados da árvore atual. Nenhum disco de VM estava versionado. O histórico de commits não foi reescrito. Verificadores históricos continuam disponíveis e foram exercitados contra o arquivo local; pendências antigas continuam pendências.

Este diretório guarda a última validação; manter apenas o resultado atual aqui e arquivar rodadas anteriores fora do Git. O registro local não substitui o resultado do GitHub Actions nem comprova configurações de cobrança da conta.
