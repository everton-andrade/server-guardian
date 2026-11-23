# Percorrer o relatório Lynis no laboratório Ubuntu

Ferramenta experimental do mantenedor: `lab/ubuntu_report_trial.py --lab ID [--rollback]`. Executar somente na VM Ubuntu24.04 descartável, com checkpoint anterior e espaço disponível. Não integra o broker e não deve ser autorizado como comando arbitrário do Agent. Os controles sysctl já homologados continuam pelo executor compartilhado e pelo protocolo assinado existente.

## Famílias e procedimento

`FILE_STEPS` declara arquivos conhecidos e reutiliza as cópias/validação de drift do piloto anterior. `PermissionTrial` guarda inode, dispositivo, proprietário, grupo e modos em journal privado; recusa symlinks, substituição de inode, modos externos, ACL/xattrs que não sabe restaurar. Arquivos ausentes no inventário de permissões são pulados, não criados. Novas declarações precisam de novo identificador se já houver journal: o journal existente representa a intenção original, não um rascunho que pode mudar silenciosamente.

- BOOT-5264: sandbox apenas dos dois serviços sintéticos. Validar unidades, daemon-reload, reiniciar e executar a aceitação da API. Não generalizar a outros serviços.
- PKGS-7370: configurar CRON_CHECK=daily em /etc/default/debsums; instalar/ativar cron e executar debsums manualmente.
- DBS-1828: configurações do PostgreSQL16 com640, preservando dono/grupo; reiniciar o banco e verificar API/SQL.
- BANN-7126/7130: avisos em issue/issue.net e Banner do SSH. Validar sshd antes de recarregar; confirmar nova conexão.
- ACCT-9626: habilitar coleta sysstat e seus timers; executar sa1 e conferir amostra.
- ACCT-9628: regras de escrita/atributos para identidade e SSH; ativar auditd e carregar com augenrules.
- ACCT-BOOT/BACKLOG: drop-ins GRUB preservam parâmetros existentes e acrescentam audit=1 e audit_backlog_limit=8192. Executar update-grub, reiniciar, conferir /proc/cmdline, auditctl -s, lost=0 e evento real de criação/remoção de canário. Consultar explicitamente `ausearch --input /var/log/audit/audit.log -k sg_ssh -i`; não aceitar serviço active como prova de captura.
- FINT-4350: AIDE com baseline privada e timer diário. Escopo /etc, /usr/bin, /usr/sbin e árvores do Guardian/app de referência. Habilitar o timer ANTES da baseline, para incluir o symlink criado em /etc. Não publicar a base de hashes, que inclui arquivos privados.
- FINT-4315: tornar /etc/aide/aide.conf a configuração autoritativa; o caminho sg-aide.conf passa a incluir essa configuração. Validar ambos explicitamente, sem duplicar políticas.
- PKGS-7370-COMPAT: normalizar CRON_CHECK=daily sem aspas; o valor POSIX continua daily e o parser simples do Lynis reconhece a configuração real.
- FILE-7524-CRONTAB/HRDN-7222: crontab600 e alvo real do assembler700. Confirmar execução por root e recusa para o usuário da aplicação; perfis de desenvolvimento que precisam compilar exigem outra política.
- FILE-7524/HOME-9304: permissões SSH/cron e home do postgres. O modo640 dos arquivos do banco permite leitura pelo grupo legítimo sem expor a todos.
- KRNL-6000: perfil de onze parâmetros somente para esta VM de interface única, sem roteamento. Ler/salvar valores antes, aplicar o arquivo explicitamente, verificar cada valor e repetir após reboot. BPF sem privilégios permanece desabilitado em modo2, que permite reversão por root; modo1 impediria reativação até reboot. rp_filter2 é o modo loose, mantido por depender da topologia. SysRq176 conserva sync/remount/reboot de emergência; modules_disabled1 não foi aplicado por ser irreversível na sessão. Valores originais de outro boot NÃO são instruções seguras de recuperação runtime.
- HRDN-7230: rkhunter com timer semanal e execução manual. Código de saída1 significa alertas para revisão, não máquina limpa. Não atualizar/ignorar avisos automaticamente para obter aprovação.

Pacotes desta rodada: cron, acct, sysstat, auditd, aide e rkhunter, sem recomendações adicionais. APT mantém validação de repositórios/pacotes. O proxy HTTPS do laboratório é transporte temporário; não modifica DNSSEC ou configuração permanente de proxy. Respeitar implantação gradual de atualizações. Não remover o kernel atual para liberar espaço antes de provar o novo boot.

## Ordem de verificação

1. Partir do checkpoint de77 pontos, verificar a API e revisar toda sugestão/aviso na ordem original. Registrar também itens não aplicáveis e dependências.
2. Instalar atualizações normais e ferramentas, verificando espaço. Capturar transcrição e pendências.
3. Aplicar cada etapa aprovada, validar configuração e testar serviços afetados. Aplicar os cinco controles existentes pelo broker, preservando o vínculo completo da transação nas consultas futuras.
4. Exercitar recuperação/reaplicação de permissões e aceitação da aplicação. Recuperação de permissões não significa rollback de pacote/serviço.
5. Reiniciar e aguardar /health/ready antes dos sete cenários HTTP/SQL. Conferir kernel, auditd, controles assinados e túnel local.
6. Encerrar todos os testes que escrevem em /etc antes do AIDE. Inicializar uma baseline confiável, conferir ausência de diferenças, modificar um canário e exigir detecção. Restaurar os bytes. Como ctime não é restaurável, exigir que TODOS os demais itens coincidam com a base anterior antes de recriar a base do canário conhecido. Qualquer diferença adicional interrompe o processo, sem atualização automática da baseline.
7. Rodar scanner, repetir API, executar Lynis integral com a mesma fonte/perfil, repetir API e AIDE. Não editar pesos, regras ou resultados.
8. Guardar relatórios originais, tentativas falhas, decisões por item e hashes. Desligar VM e criar checkpoint final.

## Limites

As etapas novas são experimentos, não controles homologados para clientes. Recuperação de modos foi exercitada. Arquivos têm backup básico herdado; ACL/xattrs, serviços habilitados, atualizações de pacotes, kernel, GRUB e a recuperação integral do perfil não estão qualificados pelo Controller–Agent. Para remover drop-ins GRUB é preciso restaurar arquivos, gerar configuração e reiniciar; para remover o perfil sysctl é preciso retirar a configuração e verificar os valores no novo boot. Não despejar valores runtime salvos de outro boot.

O checkpoint integral da VM contém também banco e identidades: não é rollback de aplicação e pode descartar dados posteriores. Nenhum mecanismo homologado anterior foi removido para viabilizar esta rodada. A promoção das famílias novas exige autorização e recibos existentes, journal de interrupções, metadados completos, planos de conflito e testes reais de recuperação antes de disponibilizá-las no aplicativo.
