# Referências Lynis do Debian 13

Cada resultado pertence ao sistema, ao perfil aplicado e ao auditor daquele ensaio. Preserve cada medição. Para atualizar a melhor marca, anexe o novo relatório, o roteiro aplicado, a medição após reboot e a situação do rollback. Uma rodada menor continua no histórico com seu próprio escopo.

| Perfil | Inicial | Ativo | Após rollback | Evidência e implementação |
|---|---:|---:|---|---|
| CLI · campanha ampliada | 66 | **84** | 70 após reverter operações, 66 após restaurar o checkpoint | [Relatório](debian13-blocos/RESULTADOS.md) · [resultados estruturados](debian13-blocos/comparacao.json) · [roteiro, pacotes e configurações](../../companies/labs/sectors/validation/debian13/README.md) · [executor das etapas](../../companies/labs/sectors/validation/debian13/campanha.py) |
| GUI XFCE · Guardian Três Fases | 63 | **78** | 63 após reboot | [Medições da VM](debian13-xfce-tres-fases.json) · [roteiro de laboratório](../../lab/GUARDIAN-TRES-FASES.md) |
| GUI XFCE · perfil principal, continuação da VM de 78 | 78 | **79** | Checkpoint de 78 restaurado, bateria reexecutada e hash do relatório anterior conferido | [Relatório](debian13-paridade/RELATORIO.md) · [evidências](debian13-paridade/comparacao.json) · [repetição com o lançador principal](debian13-paridade/lancador.json) |

O perfil CLI de 84 reuniu cinco controles consultados pelo broker e 24 etapas experimentais. Foram conferidos 19 critérios com o perfil ativo, 56 verificações de persistência e 100 pedidos em SQLite. A reversão de operações manteve os pacotes instalados. A volta integral a 66 exigiu o checkpoint. A campanha é a referência para estender o produto e repetir a comparação.

Para depurar um controle, consulte o [registro das 24 etapas aplicadas](debian13-blocos/etapas-aplicadas.json) e o [registro das etapas revertidas](debian13-blocos/etapas-recuperadas.json). A medição registra o ganho do conjunto. Ela não atribui pontos a uma alteração isolada.
