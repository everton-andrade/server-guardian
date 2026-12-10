# Debian 13 — validação nativa dos modos de hardening

Resultados: 18 reinicializações reais, 135 recibos do broker e 102 respostas do Agent verificados; 30 relatórios de API nos três modos, com sete verificações por relatório. As cópias adulteradas foram recusadas mesmo com hashes recalculados.

Escopo: instalação por terminal em uma VM Debian 13, com Controller/Agent e broker reais. Esta execução não homologa GNOME, Desktop, hardware físico, grupos com várias máquinas ou certificação CIS.

Os cinco controles sysctl integrados passaram nos modos completo (uma unidade), blocos (três unidades) e passo a passo (cinco unidades): 15 pares controle/modo. Cada modo foi aplicado com alterações reais, repetido para verificar idempotência, reiniciado para verificar persistência, revertido pelo mecanismo existente e reiniciado novamente. Os valores nativos e a ausência dos arquivos de controle foram conferidos após remover os cenários de laboratório. Os modos partem de valores nativos restaurados na mesma VM; não são cinco instalações limpas independentes.

Os cenários usam arquivos de configuração de laboratório para provocar alterações mesmo quando um valor nativo já é seguro; esses arquivos foram removidos. Não confundir os valores provocados com os padrões do Debian.

Também passaram instalação idempotente do Controller, auditoria local assinada Controller/Agent, atualização controlada e rollback de pacotes dos dois papéis, com preservação do estado privado. A atualização usa um marcador de build e não demonstra migração arbitrária de bancos de dados.

Dois testes de falha interromperam apenas a API sintética de laboratório: falha antes da alteração produziu resultado parcial sem mutação; falha após alteração provocou rollback real e impediu a tentativa do controle seguinte, com restauração confirmada após reboot. Nenhuma aplicação de cliente foi utilizada.

As três suítes Python (3.10, 3.12 e 3.13) passaram com 1.666 testes aprovados e três ignorados em cada execução. Os testes automatizados são evidência separada dos testes nativos.

O conjunto native-cli contém somente evidências públicas selecionadas, identidades públicas, hashes e assinaturas verificáveis. Nenhuma chave privada, senha ou banco privado de operação está incluído. A confiança continua sendo a do laboratório do projeto, não uma homologação independente.

Para verificar o conjunto, use no checkout correspondente:

    PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1 python3 -m lab.native_modes_report verify docs/qualifications/debian13-cli-20261129 --check-source /caminho/server-guardian

Pendências: concluir a sessão gráfica do Debian 13; depois Ubuntu Desktop 24.04, Linux Mint 22.x e Windows 11. O disco experimental do Ubuntu foi preservado; sua remoção depende da resposta à autorização pendente. Não houve envio ao GitHub.
