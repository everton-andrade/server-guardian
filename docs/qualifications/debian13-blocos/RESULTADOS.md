# Debian 13 CLI — comparação de hardening

Ensaio de laboratório sobre a mesma imagem com 100 pedidos sintéticos, API em loopback e SQLite. A fase endurecida reúne o catálogo do broker e operações experimentais de administrador local.

| Fase | Lynis | IDs Lynis | Critérios observados | Pedidos íntegros | Alertas dos perfis |
|---|---:|---:|---:|---:|---:|
| Sem aplicação | 66 | 242 | 12/19 | 100 | 13 |
| Endurecido e reiniciado | 84 | 253 | 19/19 | 100 | 13 |
| Rollback de operações e reboot | 70 | 253 | 12/19 | 100 | 13 |
| Checkpoint original restaurado | 66 | 242 | 12/19 | 100 | 13 |

## O que mudou

| Critério | Sem aplicação | Endurecido | Rollback de operações | Checkpoint |
|---|---|---|---|---|
| api disponivel | atendido | atendido | atendido | atendido |
| api leitura anonima negada | atendido | atendido | atendido | atendido |
| api recurso ausente | atendido | atendido | atendido | atendido |
| api metodo sem suporte recusado | atendido | atendido | atendido | atendido |
| api somente loopback | atendido | atendido | atendido | atendido |
| evento http 401 no journal | atendido | atendido | atendido | atendido |
| dados sinteticos restritos | atendido | atendido | atendido | atendido |
| servico api sem root | atendido | atendido | atendido | atendido |
| ssh senha vazia bloqueada | atendido | atendido | atendido | atendido |
| shadow restrito | atendido | atendido | atendido | atendido |
| ssh sem senha | atendido | atendido | atendido | atendido |
| ssh root desativado | não atendido | atendido | não atendido | não atendido |
| ssh x11 desativado | não atendido | atendido | não atendido | não atendido |
| ssh agent forwarding desativado | não atendido | atendido | não atendido | não atendido |
| ssh maxauthtries ate 3 | não atendido | atendido | não atendido | não atendido |
| shm noexec | não atendido | atendido | não atendido | não atendido |
| simbolos kernel ocultos | não atendido | atendido | não atendido | não atendido |
| fixtura sem elevacao | atendido | atendido | atendido | atendido |
| fixtura protege kernel | não atendido | atendido | não atendido | não atendido |

## Evidência de funcionamento e recuperação

- contratos api — passou
- mesmos dados — passou
- deteccao offline — passou
- boots distintos — passou
- restauracao dos criterios — passou

## Escopo e limitações

24 de 24 etapas experimentais registraram aplicação. Os cinco controles do broker mantiveram seu fluxo assinado. A comparação abrange o efeito conjunto de pacotes, perfis e configurações. A aplicabilidade e o denominador do Lynis podem variar. O índice é uma medida de configuração nesta VM.

O ensaio inclui verificações de acesso, integridade, configuração e disponibilidade e replay de eventos sintéticos. Os testes locais não certificam resistência a intrusão pela internet. PCI, CIS, NIST e ISO seguem com cobertura parcial e o perfil STIG depende de conteúdo aplicável confirmado. DNSSEC/DoT, criptografia do disco, serviços PostgreSQL, GUI e integração com Guardian Response ficaram fora da série SQLite.

As duas recuperações são medidas separadamente. P preserva ferramentas instaladas, registros e bases do laboratório. R restaura o disco provisionado anterior. Os relatórios brutos e chaves ficam privados.

## Evidências complementares da rodada

Os cinco controles do broker tiveram leituras assinadas. DMESG, HARDLINKS e SUID-DUMPS já estavam no valor desejado. KPTR e FIFOS exigiram aplicação. A API continuou pronta em cada fase. Permaneceu restrita a loopback. Os bloqueios HTTP já existiam no ramo A. O alerta SSH foi validado com replay de cinco registros sintéticos e reentrega deduplicada. Esta série exercitou a CLI e não incluiu homologação GUI, pentest externo ou carga de produção.

No ramo B, o verificador conferiu arquivos, parâmetros e opções de boot. Três verificadores independentes do Labs registraram o estado dos blocos de sistema/rede, logs e firewall após reboot. A base do AIDE teve 2.444 entradas. Um canário independente registrou um arquivo alterado e voltou a passar após restauração. Os timers de AIDE e rkhunter ficaram ativos. Não se aguardou o ciclo semanal do scanner. As referências no roteiro descrevem temas da Security+ e do OWASP WSTG.

O Lynis preservou os avisos PKGS-7388 (repositório de segurança), FIRE-4512 (iptables) e FINT-4315 (caminho habitual de configuração AIDE) na fase endurecida. A lista de regras nftables foi verificada pelo executor nativo e a base AIDE foi exercitada usando sua configuração explícita. A atualização dos índices APT na auditoria encontrou restrição de conectividade. O apt-show-versions precisou dos índices assinados do ambiente temporário para concluir o pós-instalação; o hook de atualização voltou a acusar ausência de índices na auditoria com as fontes nativas. Isso impede afirmar cobertura de correções de segurança ou prontidão para distribuição deste perfil.

Conferências específicas de persistência: 56/56. 
Após terminar as quatro medições, o Labs testou o caminho de atualização com o espelho Debian e o espelho de segurança em uma execução separada. Resultado do teste independente de índices nativos, pós-instalação e hook APT: aprovado. Os índices Lynis das quatro fases permanecem os originais.

Na recuperação o verificador isolado do bloco de acesso encontrou diferença em três arquivos SSH intermediários. O verificador composto comparou a criação e os hashes nos journals anteriores, exigiu a ausência final dos três arquivos e validou os nove alvos e o estado de nftables. Os testes específicos também exercitaram recusa de divergência de hash, arquivo remanescente e symlink.
Regressão local final: 2088 aprovados, 0 falhas, 0 erros, 3 ignorados. A primeira regressão apontou documentação gerada desatualizada após a alteração do roteiro. O documento foi regenerado antes da repetição.
