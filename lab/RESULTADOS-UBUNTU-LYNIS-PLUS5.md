# Ubuntu — resultado Lynis +5

Meta atingida na VM de referência: 67 → 77, ganho de 10 pontos.

| Coleta integral | Índice |
|---|---:|
| Baseline nativa desta rodada | 67 |
| Primeiro conjunto, antes do SSH | 71 |
| Conjunto com SSH, após reboot real | 77 |

Ubuntu Server 24.04.5 LTS amd64, kernel 6.8.0-147, PostgreSQL16.15, Lynis3.1.6. Mesma fonte instalada e mesmo default.prf nas três coletas. Não foram alterados perfil, regras, pesos ou resultados do scanner. O conjunto de testes aplicáveis do Lynis pode variar com os pacotes/configurações instalados; os denominadores originais estão nos logs. O ganho pertence ao conjunto, não equivale à quantidade de vulnerabilidades eliminadas.

## Alterações e ordem

Seguiu-se a ordem das sugestões originais, registrando as exceções em decisions.json. Limites PAM de core dump; libpam-pwquality com minlen14/enforce_for_root; padrões min1/max365 para contas futuras; UMASK027; bloqueio de carregamento de USB storage; ferramentas debsums/apt-show-versions; bloqueio de carregamento de DCCP/SCTP/RDS/TIPC; parâmetros de SSH.

A etapa SSH manteve porta, autenticação e encaminhamento local para a API. Reduziu MaxAuthTries/MaxSessions, desativou X11 e agent forwarding, limitou encaminhamento a local e habilitou log VERBOSE. Sintaxe verificada antes da recarga, nova conexão comprovada antes de cancelar recuperação temporizada. O túnel local foi exercitado após reboot. Esses limites não devem ser adotados por clientes que necessitem das funções desativadas sem outro perfil.

As propostas de GRUB, isolamento de outros serviços, reparticionamento e domínio foram adiadas com motivos. As contas bloqueadas de serviço foram preservadas. Não se adicionaram parâmetros SHA para pontuar porque PAM já usa yescrypt. A recomendação de atualização ampla/kernel ficou pendente por orçamento de disco limitado e necessidade de janela própria; o aviso de pacotes vulneráveis permanece, assim como avisos de permissões PostgreSQL. debsums ainda requer configuração de verificações periódicas. Não considerar esta VM pronta para produção.

O primeiro conjunto atingiu71. O próximo item aplicável, SSH, foi tratado como uma etapa de configuração coerente e elevou o índice a77; não houve necessidade de avançar para banners, accounting ou outros ajustes.

## Verificações executadas

- Regressão final: 1430 aprovados, 2 pulados, zero falhas/erros; cinco testes novos protegem recuperação, ordem inversa de arquivos compartilhados, symlinks, drift e preservação de yescrypt.
- API/PostgreSQL: sete cenários aprovados na baseline, após o primeiro conjunto e após reboot/prontidão. Incluem contratos, dados preservados, idempotência, autenticação/isolamento, pagamentos concorrentes, falhas do provedor, webhooks/estorno e invariantes SQL. Não é homologação de aplicações de clientes.
- Senha fraca recusada em conta temporária removida após teste.
- Recuperação dos sete ajustes de arquivos na ordem inversa; hashes de restauração registrados; reaplicação posterior.
- Reboot real, boot_id diferente, limites de core efetivos0/0, parâmetros SSH persistentes e bloqueio de módulos conferidos.
- Nova conexão SSH e túnel local HTTP /health/ready aprovados.
- Uma tentativa funcional pós-reboot foi iniciada cedo demais: seis ConnectError e uma verificação SQL aprovada. O journal confirmou API iniciando depois do SSH. Essa tentativa foi preservada; após HTTP ready, sete cenários passaram. O procedimento documentado agora exige prontidão HTTP antes da aceitação.

## Escopo e limites importantes

Os ajustes novos estão em um perfil experimental de laboratório (lab/ubuntu_profile_trial.py). Ainda NÃO são controles executáveis pelo Controller–Agent/broker e NÃO recebem recibos assinados do produto. A autorização, criptografia, broker e controles sysctl homologados não foram alterados. A promoção desses ajustes exige famílias compartilhadas de arquivos/pacotes/serviços com os contratos e testes descritos em lab/UBUNTU-LYNIS-PROFILE.md. A instalação normal do aplicativo não aplica automaticamente esse perfil.

A recuperação testada cobre arquivos declarados, conteúdo/modo/proprietário. Não desfaz instalações de pacotes, alterações PAM feitas pelo instalador do pacote, banco, initramfs, ACL ou xattrs. Existe checkpoint integral anterior da VM como proteção adicional; não se exercitou sua restauração nesta rodada e ela substituiria também os dados da VM. Não alegar rollback completo do novo perfil nem usá-lo em cliente.

Não se mediu ganho em outros sistemas, grupos simultâneos ou cargas reais de clientes nesta rodada. DNSSEC não foi modificado. Nenhuma chave privada, credencial da API, backup PAM ou disco virtual é incluído no pacote de evidências. As evidências desta rodada são artefatos do laboratório com hashes, não certificação externa nem recibos do broker.
