# Debian 13 CLI e XFCE no Server Guardian

| Medição com Lynis 3.1.6 | CLI | Desktop XFCE |
|---|---:|---:|
| Imagem com a aplicação de teste, antes do Guardian, série histórica | 66 | 63 |
| Perfil anterior após reiniciar | 84 | 78 |
| Ensaio de aproximação após reiniciar | 84 como referência histórica | 79 |
| Verificações funcionais com o perfil mais recente | 8/8 na série anterior | 8/8 neste ensaio |

Dos seis pontos de diferença inicial entre os perfis ativos, três já existiam antes do hardening. O CLI recebeu uma campanha de 24 etapas; nela havia política de senhas, restrições a armazenamento USB, permissões de ferramentas de desenvolvimento e firewall específico da rede de laboratório. Também havia diferenças de kernel e de software. Os relatórios históricos registram 253 IDs de testes distintos no CLI e 248 no desktop.

No desktop, o kernel ativo e o kernel gráfico instalado tinham a mesma versão. O Lynis selecionou para comparação o kernel cloud também presente em /boot, acusou necessidade de reboot e atribuiu 0 de 5 pontos brutos nessa verificação. O log também atribuiu 0 de 8 para a ausência do USBGuard e 0 de 3 para USB autorizado por padrão. Esses valores se referem ao desktop e não podem ser somados como explicação exata da diferença para o CLI.

## Mudanças verificadas no clone XFCE

- Sete pacotes da libc e do OpenSSL receberam as atualizações apontadas pelo APT de segurança do Debian. O aviso PKGS-7392 desapareceu. O dpkg passou na verificação de consistência.
- O SSH passou de permitir login de root por chave a negar acesso direto de root. O usuário tester entrou numa nova sessão com chave e manteve sudo. O PAM passou a verificar qualidade da senha durante a troca.
- Auditoria de boot ativa com audit=1 e backlog de 8192. Auditd e agendamento de rkhunter ativos após reiniciar. O laboratório aplicou também regras de auditoria de identidade e permissões de arquivos.
- Após o reboot, as oito verificações passaram. A API aceitou a credencial válida, recusou as inválidas, preservou 100 registros e o hash dos dados. O XFCE exibiu o relatório no NetSurf. O sistema enumerou teclado e tablet USB virtuais e placa de som. Esse ensaio não verifica periféricos físicos.
- O AIDE registrou a inclusão do drop-in de SSH e diferença de permissões em sshd_config. Para promover a configuração, é necessário rever essas diferenças antes de aceitar uma nova referência.
- O checkpoint integral restituiu a política SSH anterior, 7/8 na bateria reexecutada, a janela gráfica e o hash do relatório original de 78 pontos. O Lynis foi executado antes e depois das mudanças. No rollback foi conferido o hash da medição armazenada.

## Como ler o ganho

O desktop passou de 250/318 a 260/326. Entre os ganhos brutos, PAM passou de 0/3 para 3/3, scanner de malware de 1/3 para 3/3 e a consulta de versões de pacotes entrou com 3/3. O rkhunter trouxe binutils como dependência. A presença do montador mudou a verificação de compiladores de 3/3 para 1/3 e ativou outra sobre permissões. O Lynis descarta a parte decimal do índice.

Restam cinco pontos até a referência CLI. A prioridade para outro ciclo é homologar um firewall de entrada próprio da estação com a lista de serviços usados. Tanto o alerta sobre iptables quanto a política efetiva em nftables merecem inspeção. O APT encontrou atualizações assinadas no repositório de segurança mesmo com o Lynis emitindo aviso sobre a descoberta desse repositório. Restrições a novos dispositivos USB e ferramentas de desenvolvimento devem ser escolhas explícitas do perfil de uso.
