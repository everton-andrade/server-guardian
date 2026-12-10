# Resultado do endurecimento OpenSCAP — controller Ubuntu

Avaliação real de um clone isolado Ubuntu 24.04.5, OpenSCAP 1.3.9, ComplianceAsCode 0.1.82 e perfil CIS Level 1 Server baseado no benchmark v1.0.0. Mesmo datastream/perfil antes e depois, sem exclusões. Não equivale a Canonical USG, certificação ou homologação em servidores de clientes.

| Resultado | Antes | Depois |
|---|---:|---:|
| pass | 254 | 313 |
| fail | 92 | 39 |
| error | 1 | 1 |
| notapplicable | 61 | 55 |
| notselected | 240 | 240 |

Score XCCDF ponderado: **70,664711 → 79,506561**, de máximo100. Não é percentual de certificação. Lynis3.1.6 mediu **87**, contra86 do registro histórico; a imagem original não foi reauditada nesta etapa. A atualização dos índices APT pelo Lynis encontrou falha de acesso aos repositórios; atualidade dos pacotes não foi comprovada.

Transições:55 regras fail→pass, cinco notapplicable→pass, duas notapplicable→fail e uma pass→notapplicable (iptables, com adoção de nftables). As duas novas falhas são persistência e loopback nftables; os reboots comprovaram recuperação das regras, mas o resultado original do scanner permanece fail. As regras anti-spoof existem na configuração; validação específica por tráfego e compatibilidade do check permanecem pendentes. Nenhum pass anterior virou fail.

O score XCCDF está no JSON, separado do índice Lynis. Regras não aplicáveis/selecionadas não são aprovações. Código de saída 2 nos scans indica achados, não falha de execução.

## Alterações e provas

- Base: 15 parâmetros sysctl fora dos recursos do broker, cinco módulos de filesystem não usados, journald persistente/limitado, sudo, SSH, umask/TMOUT e /dev/shm.
- Acesso: firewall NAT com política DROP, anti-spoof de loopback, configuração criptográfica OpenSSH, pwquality, cron/at. Bloqueia SSH de origens fora do NAT de teste; ainda não é política para clientes.
- Logs: permissões de dez arquivos regulares endurecidas preservando conteúdo e propriedade. Rollback preservou eventos acrescentados. Rotação e arquivos futuros exigem política própria.
- Serviço: postgres com nologin mantendo UID/GID/propriedade. Restart, SELECT, dump de esquema e API passaram; scripts administrativos externos não foram qualificados.
- Aplicação, reboot, verificação, rollback, novo reboot e reaplicação foram exercitados. Sete verificações da API passaram nos estados restaurado e endurecido. Checkpoint integral também recuperou o estado sem nftables e voltou à cópia avançada. Isso não é rollback nativo de pacotes do produto.
- Duas chamadas SSH síncronas do firewall expiraram; conexões novas e journal comprovaram aplicação. A execução passou a usar unidade systemd destacada, polling e timer mantido até confirmação funcional. A versão corretiva passou pelo ciclo completo.
- Em cada Python 3.10/3.12/3.13: 1.472 testes aprovados, dois ignorados. Ensaios de VM são prova separada da suíte unitária.
- O workload é uma API de referência com pagamentos simulados e PostgreSQL real; não é homologação de uma API bancária externa.
- Broker, Ed25519, replay, assinaturas e evidências existentes não foram reimplementados. Os novos executores são experimentos root --lab, sem nova rota privilegiada no produto.

## Pendências preservadas por regra

P1 indica confiabilidade/funcionalidade ou erro de avaliação a investigar; P2 exige revisão de arquitetura/política. Estas prioridades são de trabalho, não uma classificação CVSS. Nenhuma pendência foi apagada para melhorar a nota.

| Regra / resultado | Prioridade e recurso | Evidência / próximo passo |
|---|---|---|
| `aide_build_database` — fail | P1: AIDE/configuração e timer locais | reviewed.xml, rule-result do mesmo ID. Reconciliar mudanças autorizadas com baseline preservado e validar leitura/execução; não substituir baseline para obter aprovação. |
| `aide_periodic_checking_systemd_timer` — fail | P1: AIDE/configuração e timer locais | reviewed.xml, rule-result do mesmo ID. Reconciliar mudanças autorizadas com baseline preservado e validar leitura/execução; não substituir baseline para obter aprovação. |
| `partition_for_tmp` — fail | P2: /etc/fstab e armazenamento de /tmp | reviewed.xml, rule-result do mesmo ID. Exige desenho de armazenamento e recuperação; adiado por complexidade e risco de boot. |
| `sudo_require_reauthentication` — fail | P1: /etc/sudoers.d/ do usuário tester | reviewed.xml, rule-result do mesmo ID. Exceção NOPASSWD do transporte de laboratório. Criar operador separado, provar chave/console e então remover exceção. |
| `accounts_password_pam_pwhistory_enabled` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_password_pam_pwhistory_enforce_root` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_password_pam_pwhistory_remember` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_password_pam_pwhistory_use_authtok` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_passwords_pam_faillock_deny` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_passwords_pam_faillock_enabled` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_passwords_pam_faillock_unlock_time` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `account_disable_post_pw_expiration` — fail | P2: /etc/default/useradd e políticas de contas | reviewed.xml, rule-result do mesmo ID. Definir política e exceções para contas técnicas; não expirar operadores automaticamente no ensaio. |
| `no_empty_passwords_unix` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `ensure_pam_wheel_group_empty` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `use_pam_wheel_group_for_su` — fail | P1: /etc/pam.d/common-* e /etc/security | reviewed.xml, rule-result do mesmo ID. Mudança da cadeia PAM exige console alternativo e ensaios de bloqueio/recuperação. Revisar nullok e su; pwquality aplicado não resolve estas regras. |
| `accounts_tmout` — fail | P2: /etc/profile.d/90-sg-scap.sh e /etc/bash.bashrc | reviewed.xml, rule-result do mesmo ID. Há configuração condicional interativa; verificar leitura efetiva pelo shell e forma esperada pelo conteúdo antes de corrigir ou declarar incompatibilidade. |
| `file_permission_user_init_files` — fail | P2: arquivos de inicialização nos diretórios pessoais | reviewed.xml, rule-result do mesmo ID. Inventariar permissões/ACL e dependências de cada usuário; não aplicar chmod recursivo em homes. |
| `root_path_all_dirs` — fail | P2: PATH do root/contexto do scanner | reviewed.xml, rule-result do mesmo ID. Identificar entradas inexistentes e sua origem; corrigir na origem sem remover diretórios necessários ao operador. |
| `package_apparmor-utils_installed` — fail | P1: pacotes/perfis AppArmor e /etc/default/grub | reviewed.xml, rule-result do mesmo ID. Qualificar perfis e processos da API/banco, instalar ferramentas e provar boot antes de impor todos os perfis ou editar bootloader. |
| `all_apparmor_profiles_in_enforce_complain_mode` — fail | P1: pacotes/perfis AppArmor e /etc/default/grub | reviewed.xml, rule-result do mesmo ID. Qualificar perfis e processos da API/banco, instalar ferramentas e provar boot antes de impor todos os perfis ou editar bootloader. |
| `grub2_enable_apparmor` — fail | P1: pacotes/perfis AppArmor e /etc/default/grub | reviewed.xml, rule-result do mesmo ID. Qualificar perfis e processos da API/banco, instalar ferramentas e provar boot antes de impor todos os perfis ou editar bootloader. |
| `grub2_password` — fail | P2: GRUB BIOS/UEFI | reviewed.xml, rule-result do mesmo ID. Exige custódia de segredo e recuperação por console; adiado. Não gravar senha fixa no código. |
| `grub2_uefi_password` — fail | P2: GRUB BIOS/UEFI | reviewed.xml, rule-result do mesmo ID. Exige custódia de segredo e recuperação por console; adiado. Não gravar senha fixa no código. |
| `package_rsyslog_installed` — fail | P2: rsyslog versus systemd-journald | reviewed.xml, rule-result do mesmo ID. Journald persistente configurado. Avaliar se o requisito de outro daemon é necessário e testar ausência de duplicação/loop. |
| `package_systemd-journal-remote_installed` — fail | P1: systemd-journal-upload e coletor remoto | reviewed.xml, rule-result do mesmo ID. Dependência bloqueante: endereço, certificados e serviço coletor reais. Não inventar URL/certificado ou enviar evidências para terceiros. |
| `systemd_journal_upload_server_tls` — fail | P1: systemd-journal-upload e coletor remoto | reviewed.xml, rule-result do mesmo ID. Dependência bloqueante: endereço, certificados e serviço coletor reais. Não inventar URL/certificado ou enviar evidências para terceiros. |
| `systemd_journal_upload_url` — fail | P1: systemd-journal-upload e coletor remoto | reviewed.xml, rule-result do mesmo ID. Dependência bloqueante: endereço, certificados e serviço coletor reais. Não inventar URL/certificado ou enviar evidências para terceiros. |
| `sysctl_net_ipv6_conf_all_accept_ra` — fail | P2: sysctl IPv6 accept_ra | reviewed.xml, rule-result do mesmo ID. Preservado para não interromper autoconfiguração IPv6; decidir por topologia e testar DNS/rotas após reboot. |
| `sysctl_net_ipv6_conf_default_accept_ra` — fail | P2: sysctl IPv6 accept_ra | reviewed.xml, rule-result do mesmo ID. Preservado para não interromper autoconfiguração IPv6; decidir por topologia e testar DNS/rotas após reboot. |
| `sysctl_net_ipv4_conf_all_rp_filter` — fail | P2: sysctl IPv4 rp_filter, arquivos e interfaces | reviewed.xml, rule-result do mesmo ID. Consulta efetiva confirmou all/default/ens3=1 e lo=0; o scanner ainda exige revisão de declarações persistentes. Validar topologia/roteamento assimétrico antes de generalizar strict. |
| `sysctl_net_ipv4_conf_default_rp_filter` — fail | P2: sysctl IPv4 rp_filter, arquivos e interfaces | reviewed.xml, rule-result do mesmo ID. Consulta efetiva confirmou all/default/ens3=1 e lo=0; o scanner ainda exige revisão de declarações persistentes. Validar topologia/roteamento assimétrico antes de generalizar strict. |
| `nftables_rules_permanent` — fail | P2: /etc/nftables.conf e nftables.service | reviewed.xml, rule-result do mesmo ID. Configuração inline e persistência foram testadas por reboot. O OVAL procura include; revisar compatibilidade do check sem converter o resultado original em pass. |
| `set_nftables_loopback_traffic` — fail | P1: nftables input/loopback | reviewed.xml, rule-result do mesmo ID. Verificar sintaxe e ordem anti-spoof contra a definição do scanner e tráfego real; não presumir correção só pelo arquivo. |
| `file_ownerships_var_log` — error | P1: /var/log/postgresql/postgresql-16-main.log / OVAL | reviewed.xml, rule-result do mesmo ID. ERROR preservado. Diagnóstico encontrou item PostgreSQL e lookup syslog ausente. Não é prova de defeito de ownership; não trocar dono que permite escrita do banco. Investigar coletor/definição. |
| `service_apport_disabled` — fail | P2: apport.service | reviewed.xml, rule-result do mesmo ID. Revisar função diagnóstica e condição habilitado/ativo; desabilitar em próximo bloco reversível se dispensável. |
| `service_timesyncd_configured` — fail | P1: /etc/systemd/timesyncd.conf | reviewed.xml, rule-result do mesmo ID. Definir NTP autorizado e provar sincronização real; relógio incorreto afeta autenticação e evidências. |
| `sshd_set_keepalive` — fail | P2: /etc/ssh/sshd_config.d/* e sshd -T | reviewed.xml, rule-result do mesmo ID. Resolver precedência efetiva. CountMax=2/interval=300 e VERBOSE permanecem; allowlist requer nomes/grupos autorizados. Não restringir operador sem alternativa. |
| `sshd_set_idle_timeout` — fail | P2: /etc/ssh/sshd_config.d/* e sshd -T | reviewed.xml, rule-result do mesmo ID. Resolver precedência efetiva. CountMax=2/interval=300 e VERBOSE permanecem; allowlist requer nomes/grupos autorizados. Não restringir operador sem alternativa. |
| `sshd_limit_user_access` — fail | P2: /etc/ssh/sshd_config.d/* e sshd -T | reviewed.xml, rule-result do mesmo ID. Resolver precedência efetiva. CountMax=2/interval=300 e VERBOSE permanecem; allowlist requer nomes/grupos autorizados. Não restringir operador sem alternativa. |
| `sshd_set_loglevel_info` — fail | P2: /etc/ssh/sshd_config.d/* e sshd -T | reviewed.xml, rule-result do mesmo ID. Resolver precedência efetiva. CountMax=2/interval=300 e VERBOSE permanecem; allowlist requer nomes/grupos autorizados. Não restringir operador sem alternativa. |

## Próximo incremento

Resolver primeiro precedência e relatórios dos controles existentes; depois AIDE reconciliado, NTP e ciclo de logs. PAM, bootloader, particionamento, imposição ampla de AppArmor e coletor TLS dependem de ensaios específicos ou infraestrutura e ficaram adiados. Separar os blocos em controles individuais e incorporar pelo contrato de contribuição/broker somente após qualificação por recurso, conflito e rollback.

Arquivos/funções executoras: lab/scap_block_trial.py apply/verify/rollback; lab/scap_access_block_trial.py apply/verify/rollback; lab/scap_log_modes_trial.py apply/verify/rollback; lab/scap_service_shell_trial.py apply/verify/rollback. O JSON contém hashes do código, resultados e transições por regra. Procedimento e limitações em OPENSCAP-LAB.md.

A imagem VM86 original permaneceu com SHA256 `2889cfa6d5992faad1dee4b128cdf861bc1f7bb9c5aa378b306c3ec6c4eb3899`. A cópia avançada foi desligada e salva no checkpoint privado scap-final-v2-service. O guard adicional de baseline /dev/shm foi validado em teste unitário e a versão final do helper foi verificada na VM; os comandos de aplicação/rollback ensaiados permaneceram os mesmos.
