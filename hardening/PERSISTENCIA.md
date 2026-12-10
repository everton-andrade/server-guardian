# Persistência, reinicialização e recuperação

Os cinco controles atuais — HARDLINKS, DMESG, KPTR, FIFOS e SUID-DUMPS — usam versão 1.1.0 e scope=persistent. As versões 1.0.0 de runtime continuam recuperáveis por suas transações originais. A migração de um controle exige nova versão e testes em VMs; mudar o scope no JSON de uma contribuição não constitui homologação.

O executor persistente usa a autorização Ed25519, proteção contra replay e recibos já existentes. A assinatura vincula a versão e o hash completo da declaração, incluindo seu scope. Transações antigas preservam a declaração original para recuperação. Não converta um plano antigo: prepare um plano novo para a versão persistente.

## Aplicar e verificar

Instale a revisão com sudo bash hardening/install.sh, conforme CONTROLES.md. No Controller, prepare e revise o plano do grupo com tools/controls_cli.py plan. A execução aprovada aplica apenas a piloto e retorna pending_reboot. O arquivo próprio segue /etc/sysctl.d/zzzz-server-guardian-ID.conf; os arquivos da distribuição são preservados.

O programa não reinicia servidores de clientes automaticamente. O operador agenda a reinicialização da VM indicada, usando seu canal administrativo habitual. Depois executa reconcile com o identificador do lote. O Controller consulta o broker assinado e verifica o arquivo, o valor em execução, a mudança do boot e os testes de saúde configurados. Um valor aplicado no mesmo boot não é tratado como persistência comprovada.

Após conferir a piloto, execute novamente o mesmo plano aprovado para liberar a próxima VM. O processo avança uma VM por vez e aguarda a verificação após cada reboot. A mesma aprovação não repete uma aplicação já concluída. O lote só fica completed depois da verificação após reboot de todos os destinos. As saídas pendentes retornam código 2; isso exige ação do operador, não uma repetição cega do comando.

No painel, use a revisão/aprovação do plano existente e a reconciliação do lote. Os relatórios HTML e JSON exibem os estados de persistência. O Controller deve continuar em outra máquina durante o reboot do Agent, conforme a arquitetura do projeto.

## Backup e conflitos

O journal registra o valor inicial, a declaração, o conteúdo e o modo do arquivo anterior antes de qualquer alteração. Arquivo inexistente também é um estado de backup válido. A escrita usa arquivo temporário, fsync, substituição atômica e sincronização do diretório. Arquivos inseguros, links simbólicos no arquivo gerenciado, mudanças externas e propriedade concorrente do recurso são recusados.

A inspeção considera os diretórios sysctl.d de fornecedor, instalação local, runtime e administrador, com precedência por nome de arquivo. Atribuições anteriores divergentes são registradas; atribuições posteriores conflitantes e sintaxe posterior não resolvida bloqueiam a aplicação. /etc/sysctl.conf é tratado de forma conservadora porque também pode ser carregado por outros mecanismos. O programa não resolve todo gerenciador externo nem reescreve arquivos de terceiros para impor seu valor.

## Rollback

No mesmo boot, a recuperação restaura o arquivo anterior e o valor inicial. Depois de outro boot, ela restaura o arquivo e retorna reboot_required. Não escreve às cegas no kernel um valor guardado em um boot antigo. Reinicie novamente e execute reconcile ou status com a mesma transação para conferir o estado recuperado.

Se a configuração original contiver um ajuste somente de runtime, ele pode não reaparecer após reboot. Nesse caso o estado não é declarado restaurado automaticamente: o operador precisa revisar a divergência. A recuperação continua disponível por root local, com sg-controls recover TRANSACAO --confirm, mesmo sem o Controller.

Uma falha nas verificações de serviço após reboot pausa o lote, solicita restauração da configuração da VM afetada e mantém as outras na fila. A conclusão dessa recuperação também exige nova verificação após reboot.

## Limites

A verificação comprova os arquivos e valores observados nas versões homologadas, não a compatibilidade universal das aplicações. Cadastre probes de API, banco e serviços do ambiente. As chaves, licenças e regras de publicação não mudam com a persistência. Reinicialização remota não foi acrescentada às operações privilegiadas do broker.

## Ordem de inicialização no Ubuntu

A homologação encontrou o Apport definindo fs.suid_dumpable=2 depois do carregamento inicial dos arquivos sysctl. Por isso o instalador habilita server-guardian-persistence.service após systemd-sysctl.service e apport.service. O serviço não desativa o Apport nem modifica sua unidade: reaplica somente os valores de transações persistentes já aprovadas e em estado applied, com arquivo gerenciado íntegro. Transações em recuperação são excluídas. A execução gera recibos de boot assinados com a identidade existente do broker.

Se um gerenciador externo alterar valores posteriormente, a inspeção detecta a divergência. Uma primeira verificação de reboot que falhe pausa o lote e tenta recuperar a VM afetada. Depois de um lote já confirmado, uma nova divergência exige revisão; o programa não remove automaticamente uma proteção já concluída. Outros gerenciadores e aplicações podem exigir perfis e verificações específicas.

Os backups preservam conteúdo e modo de arquivos regulares root:root. Arquivos com atributos estendidos ou ACLs não são substituídos silenciosamente: exigem revisão, pois essa versão não promete restaurar tais atributos. Links e modos inseguros são recusados. O arquivo e o boot observados no plano ficam vinculados à preparação da transação; mudanças antes da aplicação exigem outro plano.

A reinstalação conserva identidades, políticas e journal. A atualização registra o build do executor nos recibos de resposta. Não faça downgrade para um pacote que desconheça o escopo persistent enquanto houver transações desse escopo ativas; mantenha o pacote novo disponível para recuperação.

Os resultados e limites da rodada estão em lab/RESULTADOS-PERSISTENCIA.md. O benchmark Lynis anterior se refere à versão 1.0.0; não é apresentado como uma nova medição desta revisão. Aplicação, persistência e recuperação foram verificadas separadamente por recibos assinados.
