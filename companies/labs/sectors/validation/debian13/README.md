# Hardening principal do Debian 13 CLI e XFCE

O Labs mede o efeito conjunto do catálogo assinado e dos perfis experimentais de Debian. O operador usa uma VM descartável que tenha o serviço sintético guardian-fixture, console de recuperação e checkpoint frio. O serviço ouve em loopback, com 100 pedidos determinísticos em SQLite. Use o protocolo docs/lab/ensaio-debian13/PROTOCOLO.md para preparar o SO, a aplicação, o Lynis e as chaves. O catálogo segue o broker original. As etapas experimentais exigem administração local na VM.

## Ponto de partida e fases

Prepare a árvore confiável de código em /opt/guardian-bench/server-guardian e os utilitários da fixture em /opt/guardian-bench. Guarde versão e hash da imagem e do pacote. Com a aplicação pronta e antes de instalar o broker, desligue a VM e faça um checkpoint denominado workload. Para trabalhar com pouca memória, os ramos A e B reutilizam a mesma VM sequencialmente. O Labs guarda toda a evidência fora do disco que será restaurado.

- **A, controle.** Inicie do checkpoint. Execute as medições abaixo antes de instalar o broker ou o perfil experimental. Copie as evidências para o host e desligue.
- **B, aplicação.** Restaure workload. Instale os pacotes assinados com APT e confira o resultado de dpkg --audit. Os pacotes da série são nftables, cron, libpam-pwquality, auditd, debsums, apt-show-versions, acct, sysstat, aide e rkhunter. Execute o instalador hardening/install.sh existente e o catalogo.py apply da fixture. No checkout confiável em /opt/guardian-bench/server-guardian, execute `bash guardian-iniciar.sh --laboratorio cli aplicar` como root pelo console ou por unidade temporária do systemd, pois a conexão SSH pode ser interrompida durante a ativação do firewall. Reconecte verificando a chave do servidor e a saída final da unidade. Execute timers.sh na VM e verifique a API. Reinicie. Verifique catalogo.py rebooted e repita a medição.
- **P, recuperação das operações.** Desative os timers de laboratório criados. Execute `bash guardian-iniciar.sh --laboratorio cli restaurar` na VM e catalogo.py rollback pela identidade original. Reinicie e verifique catalogo.py restored. Repita as medições, mantendo os pacotes instalados para quantificar efeitos residuais. Guarde recibos públicos e o estado das etapas fora da VM. Se o journal sinalizar drift, registre a recusa e preserve a evidência antes da restauração da imagem.
- **R, recuperação integral.** Com a VM desligada, restaure workload. Inicie e repita todas as medições. O inventário de software e a aplicação retornam à base. Mudanças de boot ID, data e endereços efêmeros são esperadas.

## Medição idêntica em cada fase

Use Lynis com o mesmo default.prf, sudo, modo quick e arquivos distintos para log e relatório. Primeiro execute o probe da API, depois deteccao.py e depois observacoes.py com sudo. Copie a saída JSON como api.json, deteccao.json e observacoes.json. Rode guardian-security.py audit e guardian-profiles.py run com saída privada e retenha os alertas do segundo como alertas.json. O código 2 do avaliador de perfis requer leitura do relatório gerado. Rode comparar.py no host sobre o diretório que contém A, B, P e R e seus arquivos lynis.dat e JSON.

Os testes abordam temas de operações de segurança e avaliação de controles da CompTIA Security+ e os tópicos de configuração, autenticação e autorização do OWASP WSTG. A bateria registra verificações defensivas locais, integridade, autenticação, configuração efetiva e disponibilidade. A detecção usa replay de eventos SSH sintéticos em bancos temporários. A evidência deste replay cobre reconhecimento e deduplicação da regra, com transporte e notificações fora do escopo. Não é uma certificação ou pentest externo.

## Conflitos e limites

O perfil usa um único executor para cada transação e reverte em ordem inversa. Chaves sysctl compartilhadas com o bloco de sistema/rede são removidas do perfil adicional quando os valores coincidem. Valores conflitantes interrompem a operação. Os aliases históricos de AIDE e debsums são omitidos. O firewall depende de NAT privativo QEMU, lista de permissões específica, estado compatível e serviços instalados. Arquivos, permissões e recursos preexistentes continuam sujeitos aos guards do executor original. O perfil modifica políticas de uso, aplicações e serviços. É experimental e sua execução fica no Labs. A pontuação expressa o efeito do conjunto no cenário medido.

Os passos de PostgreSQL e o par API/provedor de referência exigem uma série com esses serviços. A série SQLite usa a implementação de sandbox do projeto aplicada ao serviço que realmente recebe as requisições. DNSSEC/DoT, criptografia de disco, topologias roteadas, diretórios corporativos e hardware externo exigem cenários específicos. O catálogo distribuído pelo broker preserva suas cinco operações homologadas.

### Referências metodológicas

| Objetivo de avaliação | Como a bancada o mede | Limite da evidência |
|---|---|---|
| Security+ SY0-701, domínios 2 e 4, mitigação e operações | Verifica configuração efetiva do SSH, proteção do kernel e de memória compartilhada, permissões, controles de serviços e alertas | Uma única imagem/arquitetura e uma carga conhecida |
| OWASP WSTG-CONF-06, métodos HTTP | A API local deve recusar o método de escrita sem suporte no recurso de pedidos | Um recurso e um método testados |
| OWASP WSTG-ATHN e WSTG-ATHZ, autenticação e autorização | Leitura autorizada íntegra, leitura sem token e leitura com token inválido. Conta sem privilégio é testada quanto à permissão de ler a base | API de referência de um cliente, sem matriz multi-tenant |
| Segurança operacional, detecção e recuperação | O sensor reconhece entradas SSH fictícias. O journal registra recusas HTTP reais. AIDE detecta mudança em um arquivo sintético. A restauração SQLite e os reboots são verificados | Cada resultado identifica a origem do evento e o componente efetivamente exercitado |

Referências públicas: [CompTIA Security+](https://www.comptia.org/en-us/certifications/security/) e [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/stable/).

### Recuperação composta

Na fase P, execute restauracao.py por sudo depois do reboot, além dos verificadores de sistema/rede e logs. O bloco de acesso também apertou permissões de três drop-ins SSH que os blocos anteriores haviam criado. Seu journal isolado retrata aquele estado intermediário. O verificador composto confere a criação e os hashes nos journals anteriores, exige que os três arquivos estejam realmente ausentes após o rollback e chama o verificador nativo para todos os caminhos e para o estado do firewall. Uma divergência de hash, symlink, arquivo remanescente ou regra externa interrompe a validação.

### APT em uma bancada com espelho inacessível diretamente

Em uma VM com saída normal, use as fontes Debian configuradas e exija sucesso de apt-get update --error-on=any e de dpkg --audit. Para validar a alternativa da bancada QEMU, o utilitário apt-nativo.sh requer namespace de montagem privado e o proxy AptProxy de lab/fresh_install_acceptance.py encaminhado por SSH para 127.0.0.1:18880 na VM. O proxy do Labs busca os espelhos oficiais por HTTPS. O APT do Debian verifica os metadados assinados e usa os nomes nativos dos índices, inclusive trixie-security. A visão alternativa das listas de espelhos dura somente o processo de teste. O utilitário atualiza os índices, instala apt-show-versions, repete a atualização e verifica o hook e a consistência do dpkg. É um ensaio complementar em clone descartável; rode-o fora das quatro medições comparativas.

### Comparação com o Debian Desktop XFCE

Use o mesmo Lynis e perfil nas duas VMs. Registre a nota inicial de cada imagem, os IDs dos testes executados e os avisos. O kernel, as portas, os pacotes instalados e a presença de controladores USB determinam quais testes se aplicam. Conserve a nota medida e informe as exceções por função.

Para repetir o ensaio de aproximação no desktop, parta do perfil gráfico já medido. Confirme o console, uma sessão SSH nova com usuário comum autorizado a usar sudo, a fixture e a sessão XFCE. Faça um checkpoint da VM. Com os índices Debian assinados atualizados, simule a transação APT e confira as atualizações de segurança apontadas especificamente nessa imagem. Dentro da janela de manutenção, execute `bash guardian-iniciar.sh --laboratorio xfce pacotes` no clone com checkpoint. Essa etapa atualiza os índices, mostra o plano, instala as dependências da referência e verifica o dpkg. O ensaio usa os pacotes apt-show-versions, libpam-pwquality e rkhunter. O PAM afeta futuras trocas de senha. O verificador de rootkits pode gerar alertas que exigem análise.

Execute `bash guardian-iniciar.sh --laboratorio xfce aplicar` como root dentro do clone. Teste uma nova sessão SSH, o sudo e a API antes de reiniciar. Depois do reboot, execute o Lynis completo e o avaliador referencias/avaliar.py gui pela nova sessão. Abra o relatório no XFCE e confirme a janela. Compare o hash dos registros da API. Restaure o checkpoint pelo host, repita o avaliador e confira o retorno da configuração SSH anterior. A restauração integral inclui pacotes, PAM e configurações de boot. As alterações intencionais em caminhos cobertos pelo AIDE exigem revisão da diferença antes de aprovar uma nova referência de integridade.

### Onde manter cada controle

O lançador guardian-iniciar.sh seleciona o perfil. A campanha CLI compõe os executores de arquivos, permissões, sistema/rede, logs e acesso/firewall. Os executores com nomes históricos ubuntu_profile_trial e ubuntu_report_trial também atendem Debian 13 e continuam sendo a fonte de suas operações e journals. O endereço anterior paridade-desktop.sh encaminha ao lançador. A preparação do XFCE de 78 e as verificações de integridade e agendamento estão no roteiro Guardian Três Fases. O bloco XFCE do lançador aplica a extensão de 78 para 79 sobre essa referência.

Os controles de PostgreSQL exigem uma bancada com esse serviço e recuperação dos dados. O controle de senha do Rocky tem outra plataforma-alvo. As cápsulas de instalação, o catálogo assinado do broker, os testes de persistência e os respectivos caminhos de recuperação continuam sob seus contratos próprios. O roteiro não atribui homologação Debian a esses controles por semelhança de nome.

Na imagem XFCE do Labs, confira o proxy efetivo com `apt-config dump` antes da etapa de pacotes. A imagem usada na homologação contém o arquivo de bancada /etc/apt/apt.conf.d/99sg-test-proxy, que aponta para um encaminhamento local. Se o encaminhamento mudar, ajuste esse arquivo somente no namespace de montagem do ensaio ou use o encaminhamento original. APT_CONFIG sozinho pode ser sobreposto por esse arquivo. Uma atualização de índices incompleta interrompe a aplicação.

| Código encontrado na revisão | Destino no perfil principal |
|---|---|
| Controles SG-03 para dmesg, kptr, hardlinks, FIFOs e dumps privilegiados | Catálogo versionado do broker. O modo de campanha compõe kernel-completo com os mesmos cinco controles. |
| ubuntu_profile_trial e ubuntu_report_trial | A campanha CLI seleciona as declarações por ID. O XFCE usa um subconjunto e acrescenta o controle SSH-ROOT-LOGIN, que compartilha o journal de arquivos. |
| scap_block_trial, scap_log_modes_trial e scap_access_block_trial | Etapas sistema-rede, logs e acesso-firewall do CLI. O reconciliador de KRNL-6000 verifica valores sobrepostos antes da gravação. |
| three_phases_native, three_phases_schedule e timers.sh | Preparam a integridade e os agendamentos do perfil correspondente. As verificações da fixture e dos canários pertencem ao laboratório. |
| FINT-4315 e PKGS-7370-COMPAT | Variantes para AIDE e debsums. Cada roteiro usa a variante compatível com os arquivos da imagem. |
| DBS-1828, HOME-9304 e scap_service_shell_trial | Qualificação separada com PostgreSQL. A fixture SQLite usada nas referências CLI e XFCE não cobre essas mudanças. |
| rocky_password_trial | Implementação para o mecanismo de autenticação do Rocky. A estação Debian usa PAM do Debian. |
| remote_trial | Transporte dos ensaios, com chave SSH fixada. A implementação das operações continua em seus módulos. |

### Validação de rede com dois destinos

O clone CLI pode comparar alcance de entrada e saída em IPv4 e IPv6, identidade TLS e DNSSEC por enlace. O ensaio registra a aplicação da política, o reboot e a restauração. [Roteiro de rede](rede/README.md).
