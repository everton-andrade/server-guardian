# Perfil experimental Ubuntu e meta Lynis +5

Referência: Ubuntu Server 24.04.5 LTS amd64, kernel 6.8.0-147, Lynis 3.1.6. Os testes desta rodada usam a VM persistente `noble`, com PostgreSQL 16 e a API sintética do laboratório. Não aplicar este roteiro em servidores de clientes.

`ubuntu_profile_trial.py` é uma ferramenta do mantenedor para validar propostas. Não é uma família nova do broker, nem está disponível no plano Controller–Agent. Não aceita comandos shell nas declarações e não modifica criptografia, autorização, evidências ou os cinco controles sysctl homologados. Os resultados desta rodada não homologam Ubuntu 22.04, Debian ou aplicações de clientes.

## Sequência avaliada

Seguir as sugestões do relatório original e registrar as exceções. Não modificar perfil, regras ou cálculo do Lynis para obter pontuação.

- BOOT-5122: pendente de política de segredo/recuperação do GRUB.
- BOOT-5264: sandbox já presente na API/provedor; analisar demais serviços individualmente.
- KRNL-5820: limites PAM soft/hard de core dump zerados, incluindo root. Não equivale a eliminar todos os coletores Apport/systemd.
- AUTH-9230: não adicionar parâmetros SHA para pontuar; PAM já utiliza yescrypt.
- AUTH-9262: libpam-pwquality, mínimo de 14 caracteres e enforce_for_root. Testar recusa de senha fraca em conta descartável.
- AUTH-9284: preservar contas bloqueadas de serviço.
- AUTH-9286: padrões min1/max365 dias para contas futuras; não expirar contas existentes.
- AUTH-9328: padrão UMASK027 em login.defs. Revisar compartilhamento de arquivos antes de adotar.
- FILE-6310: particionamento exige desenho/migração próprios.
- USB-1000: bloquear carregamento futuro de usb-storage; não descarregar módulos ativos ou reconstruir initramfs nesta rodada.
- NAME-4028/4404: não inventar domínio nem alterar DNSSEC.
- PKGS-7370/7394: instalar debsums e apt-show-versions. A instalação não prova integridade nem ativa verificação periódica.
- PKGS-7392: atualização geral/kernel ficou fora desta rodada, com risco residual explícito e orçamento de disco limitado no host. Não considerar o servidor atualizado ou pronto para produção.
- NETW-3200: bloquear carregamento de DCCP/SCTP/RDS/TIPC, não usados no laboratório. Aplicações que dependem desses protocolos exigem outro perfil.
- SSH-7408: LogLevel VERBOSE, MaxAuthTries3, MaxSessions2, keepalive da aplicação, sem X11/agent forwarding. Manter porta/autenticação e encaminhamento local, necessário ao túnel da API. O encaminhamento remoto deixa de ser permitido; este perfil não serve a clientes que dependam dele.

## Procedimento do mantenedor

1. VM parada: checkpoint pelo `lab/manage.py`, com nome novo; orçamento de disco verificado.
2. Subir só `noble`. Executar baseline completa da API e Lynis, guardar originais.
3. Preparar pacotes pelo APT com repositórios autenticados. O proxy HTTPS do laboratório é transporte, sem desabilitar a validação do APT. Não alterar permanentemente proxy/DNS da VM.
4. Copiar o script para caminho pertencente a root. Criar `/etc/security/pwquality.conf.d` se necessário. Aplicar cada ID aprovado com `sudo python3 /root/ubuntu_profile_trial.py ID`.
5. Antes de SSH: programar recuperação temporizada; aplicar, executar `sshd -t`, recarregar, comprovar nova conexão e só então cancelar o temporizador. Repetir o teste de túnel local.
6. Guardar o journal privado em `/var/lib/sg-ubuntu-profile-trial`. Não publicar backups/PAM/segredos junto das evidências.
7. Recuperar arquivos em ordem inversa, com `--rollback`: SSH, NETW, USB, AUTH-9328, AUTH-9286, AUTH-9262, KRNL. Validar/recarregar SSH. O arquivo login.defs é compartilhado: fora da ordem, a detecção de alteração recusa sobrescrita.
8. Reaplicar. Reiniciar e esperar `/health/ready` HTTP200 antes de iniciar a aceitação funcional. SSH acessível e systemd active não bastam para provar prontidão HTTP.
9. Executar novamente os sete cenários HTTP/SQL e a auditoria integral, com a mesma fonte/perfil Lynis. Guardar também tentativas falhas.

## Limites de recuperação e promoção

A recuperação exercitada pelo script cobre os arquivos declarados: conteúdo, modo e proprietário. Não é rollback de pacotes, banco, initramfs ou de todas as propriedades de arquivo (ACL/xattrs). Instalações de pacotes e alterações PAM têm o checkpoint integral da VM como proteção adicional; sua restauração não foi exercitada nesta rodada e substituiria também os dados da VM. Não utilizar esse mecanismo como rollback de aplicação em produção.

Para disponibilizar o perfil pelo aplicativo, ainda é necessário implementar/revisar famílias de arquivos, pacotes e serviços no executor privilegiado compartilhado, incluindo journal transacional, metadados completos, verificação de sintaxe, recuperação de interrupções, conflitos entre controles, recibos assinados e autorização existente. Não autorizar execução arbitrária do script pelo Agent. Depois, repetir aplicação, idempotência, grupos, falhas, reboot e recuperação por essas rotas. O ganho medido em laboratório não substitui essa integração.
