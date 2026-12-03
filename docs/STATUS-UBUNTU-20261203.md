# Ubuntu — resultados atuais e limites

A rodada de segurança terminou com os dois perfis desligados e seus discos preservados em arquivos privados. Código, pacotes e evidências públicas estão disponíveis neste repositório.

| Perfil | Resultado desta rodada | Pendência |
|---|---|---|
| Ubuntu Server 24.04 | Quatro reboots; atualização/rollback de Controller e Agent; dois controles 1.2.0 com persistência, rollback e aplicação final; 42 verificações de API/SQL nas seis fases finais. | Três transações 1.1.0 continuam protegidas: KPTR, FIFOS e SUID-DUMPS. Migrá-las automaticamente restauraria valores mais fracos; a migração não foi forçada. |
| Ubuntu Desktop 24.04, cloud + GNOME | Quatro reboots; cinco controles 1.2.0 com persistência, rollback e reaplicação final; 42 verificações de API/SQL nas seis fases finais; seis fases de aplicações normais e quatro de edição gráfica comprovadas. | Homologação gráfica parcial: houve falhas do automatizador de edição após rollback; editor e navegador nativo finais não foram qualificados nesta rodada. |

No Desktop, os valores finais são kernel.kptr_restrict=2, fs.protected_fifos=2 e fs.suid_dumpable=0, além de dmesg_restrict=1 e protected_hardlinks=1. O rollback voltou ao baseline e a reaplicação foi comprovada após outro boot. Não houve nova medição de índice Lynis ou certificação CIS/USG.

Uma chamada de pagamentos concorrentes da API **sintética** recebeu HTTP 503 na primeira conferência após reboot, antes do hardening. O PostgreSQL registrou um único pagamento aprovado. Os sete testes repetidos no mesmo boot passaram após conferir o provedor; a causa original não foi comprovada. O erro e o reteste permanecem nas evidências; o timeout e o HTTP 200 esperado não foram relaxados.

Os testes usam uma VM por perfil e um Agent local com dois grupos lógicos. Isso não homologa comunicação entre duas VMs independentes, uma ISO Desktop, hardware físico ou todas as aplicações/bancos de um cliente. Fontes de eventos parciais ou inacessíveis continuam aparecendo nos relatórios.

## Baixar e começar

[Pacotes dos quatro sistemas](VERSOES-DISPONIVEIS.md) · [Primeiro teste em uma máquina](TESTE-UMA-MAQUINA.md) · [Vagrant](TESTE-VAGRANT.md) · [Várias máquinas](TESTE-VARIAS-MAQUINAS.md).

Os pacotes mais recentes incluem README, relatório HTML para leitura, JSON e evidências verificáveis. Os arquivos R1 anteriores são históricos: registram a atualização do programa em outro escopo e não substituem a rodada atual de controles.

## Evidências

- [Ubuntu Server: relatório](qualifications/ubuntu2404-server-20261203/relatorio.html), [métricas](qualifications/ubuntu2404-server-20261203/resultado.json) e [verificação](qualifications/ubuntu2404-server-20261203/LEIA-ME.md).
- [Ubuntu Desktop: relatório](qualifications/ubuntu2404-desktop-20261203/relatorio.html), [métricas](qualifications/ubuntu2404-desktop-20261203/resultado.json) e [verificação](qualifications/ubuntu2404-desktop-20261203/LEIA-ME.md).
- [Procedência da fonte congelada](../release/base-atual.json).

A fonte nativa desta rodada é o ZIP docs1 de SHA256 5988060ae335b2c4543f26082e33a6317bf9087c0009c8ff1bac3af0320f644c. O checkout publicado acrescenta documentação, manifestos e CI. O código de runtime corresponde ao R1; o único ajuste desde a base Debian anterior trata a ordem dos argumentos da CLI de eventos. Não houve reimplementação de criptografia, autorização, broker ou evidências.

As qualificações Debian GUI/CLI anteriores são preservadas com a fonte que foi realmente executada. Não foram reexecutadas na base R1/docs1 nesta rodada. Próximos trabalhos: migração segura dos três controles legados do Server, automação gráfica e investigação do HTTP 503 no Desktop, alinhamento nativo dos perfis Debian com a nova fonte.
