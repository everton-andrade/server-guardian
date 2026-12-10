# Campanha de hardening em Debian 13 CLI

O Labs mede o efeito conjunto do catálogo assinado e dos perfis experimentais de Debian. O operador usa uma VM descartável que tenha o serviço sintético guardian-fixture, console de recuperação e checkpoint frio. O serviço ouve em loopback, com 100 pedidos determinísticos em SQLite. Use o protocolo docs/lab/ensaio-debian13/PROTOCOLO.md para preparar o SO, a aplicação, o Lynis e as chaves. O catálogo segue o broker original. As etapas experimentais exigem administração local na VM.

## Ponto de partida e fases

Prepare a árvore confiável de código em /opt/guardian-bench/server-guardian e os utilitários da fixture em /opt/guardian-bench. Guarde versão e hash da imagem e do pacote. Com a aplicação pronta e antes de instalar o broker, desligue a VM e faça um checkpoint denominado workload. Para trabalhar com pouca memória, os ramos A e B reutilizam a mesma VM sequencialmente. O Labs guarda toda a evidência fora do disco que será restaurado.

- **A, controle.** Inicie do checkpoint. Execute as medições abaixo antes de instalar o broker ou o perfil experimental. Copie as evidências para o host e desligue.
- **B, aplicação.** Restaure workload. Instale os pacotes assinados com APT e confira o resultado de dpkg --audit. Os pacotes da série são nftables, cron, libpam-pwquality, auditd, debsums, apt-show-versions, acct, sysstat, aide e rkhunter. Execute o instalador hardening/install.sh existente e o catalogo.py apply da fixture. Instale campanha.py como root em /opt/guardian-bench. Execute campanha.py --lab apply como root pelo console ou por unidade temporária do systemd, pois a conexão SSH pode ser interrompida durante a ativação do firewall. Reconecte verificando a chave do servidor e a saída final da unidade. Execute timers.sh na VM e verifique a API. Reinicie. Verifique catalogo.py rebooted e repita a medição.
- **P, recuperação das operações.** Desative os timers de laboratório criados. Execute campanha.py --lab rollback na VM e catalogo.py rollback pela identidade original. Reinicie e verifique catalogo.py restored. Repita as medições, mantendo os pacotes instalados para quantificar efeitos residuais. Guarde recibos públicos e o estado das etapas fora da VM. Se o journal sinalizar drift, registre a recusa e preserve a evidência antes da restauração da imagem.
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
