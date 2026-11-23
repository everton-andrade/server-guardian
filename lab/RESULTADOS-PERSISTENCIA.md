# Persistência e recuperação — 20 de novembro de 2026

Os cinco controles SG-03-DMESG, SG-03-FIFOS, SG-03-HARDLINKS, SG-03-KPTR e SG-03-SUID-DUMPS foram promovidos para 1.1.0, scope=persistent. O modelo de contribuição continua sendo JSON; backup, escrita, recuperação e evidências pertencem ao executor comum. Os recibos públicos atuais estão em controls/homologation/*-1.1.0.json.

## Evidências reais

As 15 combinações de controle e sistema passaram em Ubuntu 22.04, Ubuntu 24.04 e Debian 13. Cada caso inclui valor inicial diferente do desejado, aplicação e repetição, arquivo gerenciado, reboot real, leitura assinada do valor persistido, restauração do arquivo, segundo reboot e leitura assinada do estado recuperado. As configurações de baseline criadas para o teste foram removidas. Elas não são usadas para divulgar ganho no índice Lynis.

O caso Debian foi retomado após uma falha de reutilização da porta SSH do laboratório. Foram utilizados os recibos genuínos de aplicação e repetição preservados no journal. A verificação de primeiro boot, o rollback e o segundo boot foram concluídos; não foram fabricados nem reassinados recibos antigos.

No Ubuntu, o Apport sobrescrevia fs.suid_dumpable após o carregamento dos arquivos sysctl. A primeira rodada recusou essa persistência. O serviço próprio server-guardian-persistence.service, executado depois do Apport, resolveu o conflito para as políticas aprovadas ainda ativas. Os recibos de boot dos dois Ubuntus registram 2 → 0; após rollback e reboot, os dois voltaram a 2. O Apport não foi desativado ou modificado. No Debian, a baseline deliberada foi 1, a política persistiu 0 e a recuperação voltou a 1, antes da limpeza da fixture.

Os testes de grupo confirmaram alteração externa preservada, recusa de aplicação sobre plano desatualizado, falha HTTP com restauração da piloto, outra VM na fila, aplicação sequencial com espera de reboot, reconciliação e repetição. O controle DMESG passou pelo ciclo completo em grupo nos dois Ubuntus. Uma nova VM só é liberada após conferir a anterior.

A interrupção do broker após escrever no kernel foi exercitada nas três VMs com KPTR. A recuperação funcionou com a declaração retirada do catálogo; a exclusão mútua entre o executor legado e o persistente passou. O rollback persistente após outro boot exigiu nova reinicialização e só então foi confirmado.

A fixture HTTP/SQLite com KPTR 1.1.0 passou nas duas VMs Ubuntu durante aplicação e recuperação no mesmo boot: respostas HTTP, registro, integridade SQLite e PID preservados. Essa fixture não é um teste de API durante reinicialização. A persistência e o ciclo de reboot foram exercitados pelos outros testes; aplicações reais precisam de probes próprios no grupo.

## Qualidade e limites

A suíte passou com 1392 testes aprovados e um ignorado em cada ambiente Python 3.10, 3.12 e 3.13. O workflow passou pela validação local. A versão do executor aparece nos recibos de resposta. Não foi realizada uma nova medição do índice Lynis nesta rodada; o benchmark publicado anteriormente é histórico da versão 1.0.0 em runtime.

O programa detecta arquivos e boots alterados após o plano. Links, modos inseguros, backups inválidos e atributos estendidos não suportados são recusados. Configurações posteriores conflitantes bloqueiam a aplicação; alterações externas do arquivo gerenciado não são sobrescritas pelo serviço de boot. A recuperação permanece disponível por root local, inclusive sem o Controller.

O serviço de boot só reaplica transações em estado applied com arquivo íntegro. Transações em recuperação são excluídas. Não há operação remota de reboot adicionada ao broker: o operador controla a janela de manutenção. Os arquivos e valores observados não garantem compatibilidade universal com aplicações, gerenciadores externos ou configurações não homologadas.
