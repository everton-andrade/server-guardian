# Debian 13 com GNOME — etapa 2 concluída no escopo testado

Base sg-base-20261201-01; código SHA256 `2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d`, preservado.

- Modos completo, blocos e passo a passo: cinco controles por modo.
- 15 reboots de hardening e um com coleta desativada; persistência e rollback verificados.
- 231 verificações HTTP/PostgreSQL; 128 recibos do broker e 139 respostas do Agent validados pelos verificadores existentes.
- 30 verificações nativas da CLI e 24 capturas gráficas revisadas.
- Atualização B com marcador de build, execução do runtime e reversão A com preservação do estado privado; migração de esquema não integra esse ensaio.
- Seis capturas sintéticas de reprodução, cada uma vinculada a um boot diferente; nenhuma captura de microfone.
- Arquivos, assinaturas do broker, assinaturas do Agent e alteração do código congelado foram rejeitados nos testes negativos da entrega extraída.

A bancada usa imagem oficial cloud, GNOME e kernel genérico em hardware emulado. Uma VM; grupos lógicos não equivalem a uma frota de máquinas diferentes. As campanhas usam o driver de laboratório contra o broker real; o Controller instalado é validado separadamente para painel, auditoria, eventos e releases. Os controles foram executados sequencialmente, restaurando os valores e removendo as políticas de teste entre os modos. Não houve ensaio limpo por controle nem medição nova de Lynis.

Um perfil Epiphany restaurando cinco abas apresentou travamento. O mesmo boot endurecido passou com perfil nativo isolado e sandbox padrão. Estabilidade multitab permanece não homologada. As falhas e a recuperação do adaptador foram preservadas nos diagnósticos.

A VM foi desligada, e seus três discos persistentes conservaram os hashes após reinício do ambiente. Imagens, identidades e credenciais privadas não integram o ZIP de distribuição.

Entrega local: `server-guardian-debian13-desktop-etapa2.zip`, com código, relatório HTML, instruções, JSON, evidências públicas e verificador offline. Os testes locais de 01/12 foram reaproveitados para a base imutável; não substituem o ensaio nativo. Nada foi enviado ao GitHub.

Somente a etapa 2 foi fechada. Próxima fila, ainda não executada neste fechamento: Debian 13 CLI mínimo novo, Ubuntu Server 24.04, Ubuntu Desktop 24.04 e matriz comum.
