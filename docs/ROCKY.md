# Rocky Linux — adaptação e limites

Alvo: Rocky Linux **10.3 x86_64**, Python 3.12 nativo e CPU compatível com **x86-64-v3**. Rocky Linux é uma distribuição comunitária compatível com RHEL, mantida pela RESF; não é um produto da Red Hat nem uma distribuição específica para testes de invasão. Suporte ao Rocky não declara suporte a RHEL, AlmaLinux, Rocky 9 ou outras versões.

A [rodada nativa](RESULTADOS-ROCKY.md) cobre cinco controles isolados e em lote, grupos, falhas, papéis separados e PAM experimental. O [guia de testes](ROCKY-TESTES.md) explica os checkpoints preparados e os limites. A [homologação de 27/11/2026](RESULTADOS-HOMOLOGACAO-1.2.0.md) acrescentou os recibos 1.2.0 das quatro plataformas e resolveu essa pendência de empacotamento.

## Instalar Controller ou Agent

Execute dentro da pasta extraída de uma entrega com `release-manifest.json`, em uma VM descartável inicialmente:

```sh
sudo dnf install -y python3 python3-pip python3-cryptography libselinux-utils policycoreutils openssh-clients sudo
python3 guardian-platform.py
python3 guardian-install.py --prefix "$HOME/.local/share/server-guardian/controller" install --source "$PWD" --role controller
```

Na VM que terá o Agent, use:

```sh
python3 guardian-install.py --prefix "$HOME/.local/share/server-guardian/agent" install --source "$PWD" --role agent
```

O instalador cria ambientes virtuais e precisa baixar as dependências Python da entrega, ou receber um wheelhouse compatível por `PIP_NO_INDEX=1 PIP_FIND_LINKS=/caminho/das/wheels`. Instalar os papéis não cadastra máquinas, não cria confiança SSH automaticamente e não autoriza hardening. Continue pelo [guia de instalação e autorização](../hardening/INSTALAR.md) e pelo [executor declarativo](../hardening/CONTROLES.md); use os caminhos e o usuário reais da VM, sem copiar credenciais do laboratório.

O broker mantém o instalador e o protocolo existentes:

```sh
sudo bash hardening/install.sh
```

Mantenha verificação GPG dos RPMs e validação TLS nos repositórios. Não use opções para ignorar assinaturas ou certificados. Se o laboratório não alcançar os repositórios, registre o bloqueio ou disponibilize um transporte/cache autenticado; isso não autoriza alterar a política de rede do cliente.

## Escopo inicial

O catálogo inclui cinco controles persistentes: `SG-03-DMESG`, `SG-03-FIFOS`, `SG-03-HARDLINKS`, `SG-03-KPTR` e `SG-03-SUID-DUMPS`. Eles reutilizam os mesmos executores, autorização Ed25519, proteção contra replay, backup, recibos assinados e recuperação. O modelo está em [platforms/rocky-10.json](../platforms/rocky-10.json). O relatório da entrega determina quais ensaios foram concluídos; uma declaração de plataforma não é homologação.

Há também um [experimento independente de política de senhas](ROCKY-SENHAS.md), com PAM/authselect nativos preservados, journal e rollback. Ele afeta novas trocas de senha e permanece separado dos controles liberados pelo broker.

Essas restrições podem afetar diagnóstico do kernel, depuração, análise de falhas e aplicações que usam FIFOs ou hardlinks. Teste a carga real e revise o plano antes de aplicar. Valores já seguros podem gerar apenas conformidade, sem alteração nem ganho adicional no Lynis.

A versão declarativa passou de 1.1.0 para 1.2.0 porque incluir uma plataforma muda o hash assinado do controle. Atualize o catálogo no Controller e no broker antes de criar planos novos. Transações antigas conservam a declaração original no journal para recuperação; não substitua seus metadados manualmente. Não há promessa de downgrade para um executável anterior que desconheça Rocky. O contrato de estado do instalador permanece o existente.

## Limites e próximos adaptadores

Mantenha **SELinux Enforcing**. Em caso de bloqueio, investigue contexto, propriedade e AVC; não desative SELinux e não gere uma política ampla automaticamente. A política criptográfica testada é **DEFAULT**. FIPS exige avaliação própria de compatibilidade com Ed25519; não foi qualificado.

O executor agora consulta `matchpathcon` para validar o contexto padrão do arquivo e rotula o inode temporário antes da substituição atômica. `security.selinux` só é aceito quando corresponde ao contexto completo esperado pela política nativa. ACLs, capabilities, atributos de usuário e contextos personalizados continuam exigindo revisão. A consulta ausente ou com falha bloqueia a operação; não há fallback permissivo. O journal de conteúdo/modo e as declarações antigas continuam no formato existente; contextos personalizados não são importados nesse formato.

Um artefato criado pelo código anterior no laboratório tinha o usuário SELinux `unconfined_u` em vez de `system_u`. Foi revisado e reparado pontualmente antes de recuperar a transação interrompida. Isso não é reparo automático de arquivos do cliente. Se uma instalação anterior apresentar esse bloqueio, preserve o journal e revise conteúdo, origem e contexto com o administrador; não aplique `restorecon -F` em lote para contornar a recusa.

Preserve o gerenciador e as regras de firewall existentes. A imagem de laboratório tinha firewalld inativo; esta rodada não valida firewalld ativo nem o habilita silenciosamente. Não execute o firewall experimental de topologia Ubuntu/QEMU no Rocky.

A instalação da API de referência com PostgreSQL nativo e o ensaio independente de qualidade de senhas foram adaptados e testados em laboratório. A integração produtiva de senhas no executor autorizado, perfis corporativos authselect/PAM, firewalld, NetworkManager/DNSSEC/DoT, FIPS e recuperação de alterações SELinux ainda exigem seus próprios contratos e testes. O ensaio separado de restauração de banco também permanece fora desta qualificação Rocky. Os ensaios Ubuntu/Debian continuam recusando Rocky. USG não se aplica; uma futura auditoria OpenSCAP precisa de conteúdo correspondente ao Rocky/RHEL e à versão, com proveniência explícita.

O bootstrap Vagrant/Netplan histórico não foi adaptado. Não execute `lab.sh up` para provisionar Rocky. Não há auditoria CIS completa, índice Lynis novo, qualificação de todas as combinações ou teste das aplicações do cliente nesta fase.

## Critérios de laboratório

Use imagem oficial com hash publicado conferido, chaves próprias por laboratório e acesso de console. Execute instalação dos dois papéis, auditorias assinadas, atualização com preservação exata do estado e rollback do código. Para os cinco controles, teste aplicação e repetição, reboot, rollback, novo reboot e restauração dos valores nativos após remover os fixtures. Registre os boot IDs e confirme SELinux Enforcing durante todas as fases.

Fixtures que tornam o estado deliberadamente divergente pertencem somente à VM descartável. Não significam ganho de pontuação no sistema limpo. Um lote combinado não comprova cada controle isoladamente em uma nova VM nem substitui a validação de aplicações reais.

Mantenha as três bases de trabalho existentes. As duas VMs temporárias desta adaptação devem ser desligadas e removidas depois de preservar relatórios, recibos e proveniência. Não distribua discos, seeds, chaves privadas ou backups de clientes.
