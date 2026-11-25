# Ubuntu — auditoria até o final do relatório

Índice medido: 77 → 86. Ganho nesta rodada: 9; ganho acumulado desde a baseline67: 19.

Todas as29 sugestões/avisos do relatório de partida foram percorridos e classificados, na ordem original, em decisions.json e na tabela HTML. Isso não significa que todas as recomendações foram aplicadas. Itens dependentes de infraestrutura, incompatíveis com o uso ou com recuperação ainda não qualificada permanecem identificados.

Ubuntu Server24.04.5 LTS amd64, kernel6.8.0-147, PostgreSQL16.15, Lynis3.1.6, VM QEMU de laboratório. Mesma fonte e default.prf do Lynis, sem alterar regras, pesos ou resultados. Instalações/configurações podem mudar os testes aplicáveis e seus denominadores: os logs integrais são a evidência, não uma projeção de pontos por controle.

## Melhorias verificadas

- Sandbox adicional da API e do provedor: avaliação systemd-analyze security8.3→3.8, com a aplicação funcionando. Perfil restrito a esses dois serviços.
- Quatro atualizações normais do APT: distro-info, python3-distro-info, python3-jwt e snapd. Metadados e pacotes autenticados pelo APT; proxy de transporte temporário, sem configuração permanente ou alteração de DNSSEC.
- debsums com rotina diária configurada e verificação manual executada; cron ativo. Não se aguardou um ciclo real de24h.
- Configurações PostgreSQL640 mantendo dono/grupo, home do postgres750, sshd_config600 e diretórios cron700. Banco reiniciado; recuperação de modos originais, aceitação da API e reaplicação exercitadas.
- Avisos de acesso local e SSH, preservando autenticação, porta e túnel local.
- Contabilização de processos ativa, execução de true comprovada por lastcomm; sysstat com amostra real e timers de coleta.
- Auditd com regras específicas de identidade e SSH; audit=1 e backlog8192 desde o boot. Perda inicial de93 eventos foi detectada e corrigida; no boot final lost=0 e evento real de criação/remoção de arquivo foi comprovado no log explícito.
- AIDE com baseline privada de11956 entradas e timer diário, cobrindo /etc, /usr/bin, /usr/sbin e árvores do Guardian e da API de referência. Teste limpo, adulteração detectada, demais arquivos íntegros antes de renovar a base do canário controlado e serviço de verificação aprovado. Não há atualização automática de baseline para ocultar diferenças.
- Cinco controles sysctl existentes aplicados pelo broker e consultados após reboot com recibos assinados verificados. Onze parâmetros adicionais experimentais foram lidos e comparados individualmente após reboot.
- Rkhunter instalado, timer semanal configurado e varredura registrada: testes habilitados concluídos pelo log, com alertas preservados e sem código de saída observado após timeout da conexão. Instalação do scanner não comprova ausência de malware; seus alertas e limites permanecem no resultado.

## Verificação funcional e tentativas

Regressão:1437 aprovados,2 pulados, zero falhas/erros. Sete testes novos protegem recuperação de permissões, drift, substituição de inode, symlinks, recusa de ACL/xattrs não suportados e preservação de outras configurações.

Os sete cenários HTTP/SQL foram repetidos nos marcos relevantes: baseline, sandbox, reinício do banco, recuperação de permissões, reboots, scanners e auditoria final. Verificam autenticação/isolamento, dados preservados, idempotência, pagamentos concorrentes, erros do provedor, webhooks/estornos e invariantes SQL. Túnel local SSH comprovado após reboot. Não houve restauração/apagamento do banco para obter aprovação.

A consulta inicial ao broker usou um vínculo diferente do original e foi corretamente recusada; o roteiro foi corrigido para preservar a intenção assinada. Não houve mudança no broker. Uma consulta ausearch por SSH sem entrada explícita não encontrou eventos; a leitura de /var/log/audit/audit.log comprovou os registros. Não confundir falha de coleta do roteiro com ausência de captura.

O primeiro ensaio AIDE detectou mudança extra no diretório SSH causada por outro teste e recusou rebaseline. Artefatos foram preservados; testes passaram ao executar sequencialmente, depois das alterações de configuração. A alteração controlada do canário também foi detectada sem remover verificações de segurança.

## Pendências e decisões preservadas

- Kernel novo: pendente por margem de disco insuficiente no host (aproximadamente220MB na decisão, abaixo de100MB no encerramento), preservando kernel atual e checkpoints. Dez atualizações do systemd/udev continuam seguindo implantação gradual do Ubuntu; não foi forçada essa política. O servidor não deve ser considerado totalmente atualizado.
- GRUB: senha depende de custódia do segredo e recuperação operacional. Auditoria no boot foi configurada sem alterar a autenticação do bootloader.
- Partições separadas: exigem desenho e migração de armazenamento. FQDN/domínio e destino remoto de logs exigem dados reais do cliente; não foram inventados nem simulados como infraestrutura de produção.
- Isolamento dos demais serviços precisa de perfis próprios. O sandbox da API não homologa SSH, banco ou serviços de rede.
- BPF sem privilégios permanece desabilitado em modo2, reversível por root; modo1 impediria reativação até reboot. rp_filter2 é loose e depende da topologia. SysRq176 preserva sync/remount/reboot de emergência. modules_disabled1 foi evitado por bloquear carregamento de módulos de modo irreversível na sessão.
- Yescrypt foi preservado; parâmetros SHA sem efeito não foram acrescentados para pontuar. Contas bloqueadas de serviço foram mantidas. Porta SSH e encaminhamento local necessário à API também foram preservados.
- Não foi instalado outro gerenciador de configuração apenas para o scanner reconhecer uma marca; Server Guardian já executa controles assinados.

## Correções encontradas na coleta intermediária de85 pontos

A coleta revelou que o caminho personalizado do AIDE não era reconhecido pelo scanner. A política foi centralizada em /etc/aide/aide.conf e o caminho de serviço inclui essa mesma configuração. Ambos foram validados explicitamente. CRON_CHECK="daily" já funcionava no shell; a normalização para CRON_CHECK=daily mantém a semântica e permite que o parser simples do Lynis reconheça a rotina. Não houve edição do scanner.

O crontab instalado recebeu600. O assembler, trazido como dependência das ferramentas, foi restrito a root; a aplicação não precisa compilar no servidor. Execução por root e recusa ao usuário da API foram comprovadas. As diferenças em relação à baseline AIDE anterior foram comparadas com uma lista explícita de arquivos da política antes da nova baseline; outras diferenças impedem atualização.

A varredura rkhunter completou os testes habilitados na configuração do pacote e deixou resumo/rodapé nativos. A conexão SSH de coleta expirou aos900s, mas o processo remoto continuou. O código de saída do processo não foi coletado; não alegar exit0. O teste de versões de aplicações consta desabilitado na configuração do pacote, conforme o log; não foi habilitado nem apresentado como coberto.

Alertas preservados: ausência de PermitRootLogin explícito no arquivo principal (configuração efetiva consultada separadamente), arquivos de memória compartilhada PostgreSQL em /dev/shm e arquivos ocultos /etc/.updated e backup de systemd-resolved. A origem/uso foi contextualizada sem remover arquivos nem acrescentar exceções ao scanner. Não é comprovação de ausência de malware.

A atualização de índices feita pelo próprio Lynis sem o proxy falhou; a auditoria terminou com os índices locais previamente atualizados nesta rodada. Não interpretar desaparecimento de um aviso do scanner como comprovação de que todo pacote ou kernel está corrigido.

## Limites da entrega

Os novos ajustes permanecem em lab/ubuntu_report_trial.py, fora do Controller–Agent. Apenas os cinco controles já homologados desta rodada usam o broker assinado. Não há novos controles de arquivos/pacotes/serviços disponíveis no aplicativo. Criptografia, autorização, proteção contra replay e evidências existentes não foram reimplementadas ou enfraquecidas.

Recuperação de permissões foi exercitada. Backups básicos dos arquivos foram mantidos, mas rollback integral de pacotes, serviços, GRUB, parâmetros adicionais e metadados completos ainda não está qualificado. Valores runtime de outro boot não devem ser restaurados cegamente. O checkpoint integral contém também banco e identidades; não equivale a rollback de aplicação e sua restauração não foi testada nesta rodada.

Resultado de uma VM, não de Debian, Ubuntu22.04, grupos simultâneos, aplicações de clientes, escala ou carga de produção. Artefatos de laboratório, não certificação externa. Nenhuma credencial, chave privada, backup PAM, base privada AIDE ou disco virtual é incluído nas evidências públicas. A integração no executor compartilhado e a homologação dessas novas famílias continuam necessárias antes de distribuição para uso em clientes.

Foram classificados 31 registros:29 do relatório inicial e2 introduzidos pelas ferramentas instaladas. Coleta intermediária85 e tentativas anteriores também foram preservadas.
