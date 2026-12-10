# Ensaio comparativo do Server Guardian em Debian 13 CLI

**Pergunta.** Na mesma máquina, com os mesmos 100 pedidos fictícios, quais comportamentos mudam ao aplicar o catálogo do broker? A API continua atendendo? O que permanece depois de reiniciar e o que volta ao estado inicial depois da recuperação?

## Preparação

Use uma VM descartável nova da imagem Debian 13 genericcloud amd64 identificada em `imagem-debian.json`. Confira o SHA-512 antes de iniciar. Se o endereço latest entregar outra imagem, identifique-a como uma nova série. No ensaio usamos QEMU, disco diferencial de 12 GiB sobre a base somente leitura, 2 vCPUs, 1536 MiB de RAM e cloud-init. Crie o usuário de laboratório tester com chave SSH exclusiva e sudo, desative login de root e senha por SSH e encaminhe a conexão apenas pelo loopback do host. O projeto fornece o criador de imagens em `lab/fresh_install_acceptance.py` e o gerenciador em `lab/manage.py`. A base crua inclui o provisionamento mínimo de acesso e a ferramenta de medição.

Copie os scripts deste kit para `~/ensaio` dentro da VM. Use a mesma versão do Lynis em todas as fases. Extraia o arquivo de distribuição confiável do Lynis para `/opt/guardian-bench/lynis`, como root. A versão desta série é 3.1.6, SHA-256 do tar.gz 0513f62ba5ab615c4333827b804237d58cf7bd623d09e1b4918d3fc85f08fc70. Registre a versão e o SHA do ZIP do Guardian. Para repetir esta rodada use 0.4.0-dev.15, SHA-256 b4c65c72fd92b0c5b3002872d10fd59a8de45e1b081da3ef627bea310433de7e. Mantenha repositórios, conectividade, edição, privilégio do auditor e kernel constantes. Uma alteração de versão inicia outra rodada com a mesma base.

## Execução dentro da VM

1. Na conta tester, rode `cd ~/ensaio && bash etapa.sh raw`. Guarde a medição antes de instalar a aplicação.
2. Disponibilize a fonte íntegra do ZIP em `/opt/guardian-bench/server-guardian` como root. Execute `bash etapa.sh before`. O serviço de teste usa apenas loopback, SQLite e dados determinísticos. Nesta fase o Guardian só faz o diagnóstico.
3. Execute `bash etapa.sh applied`. O broker lê os cinco ajustes, registra uma transação para cada alteração necessária e verifica as assinaturas. Valores já conformes são preservados. Se a aplicação falhar, guarde transações e recibos antes de tentar novamente.
4. Execute `sudo systemctl reboot`. Reconecte, entre em `~/ensaio` e execute `bash etapa.sh rebooted`. O boot ID precisa mudar e a API deve responder.
5. Na VM descartável, execute `python3 catalogo.py rollback`. Se os recibos forem verificados, execute `sudo systemctl reboot`. Reconecte e rode `cd ~/ensaio && bash etapa.sh restored`.
6. Execute `sudo python3 evidencia.py > comparacao.json`. O código de saída 0 exige os critérios do relatório. Um resultado falso deve ser investigado individualmente. Se o Debian de origem já ocultar os símbolos do kernel, registre a proteção preexistente e a impossibilidade de demonstrar essa transição. Evite baixar proteções para criar diferenças artificiais.

## Como interpretar

O controle positivo da API é a consulta autenticada, que deve devolver os 100 registros na ordem e conteúdo esperados. Os controles negativos são a mesma consulta sem credencial e com token inválido. Ambos devem retornar 401 e corpo vazio de registros. Uma cópia SQLite é restaurada em outro banco em memória e comparada linha por linha. O teste local de visibilidade registra apenas se uma leitura administrativa rotineira ainda pode ver algum endereço de símbolo do kernel. Nomes e endereços são descartados.

Compare a fase com API antes da aplicação à fase com API depois da aplicação. Use a máquina crua para quantificar o efeito da própria carga. Classifique cada achado como novo, resolvido, preexistente, persistente, restaurado ou inconclusivo. Um bloqueio presente na linha de base pertence à aplicação ou ao SO original. A mudança de um índice exige leitura dos achados individuais. A restauração dos valores do catálogo pode coexistir com diferenças de pontuação causadas pela instalação do serviço, pelos logs ou pelo estado da máquina.

Os arquivos privados ficam em `~/results` e `~/bench-transactions`. A segunda pasta inclui a identidade do laboratório. Compartilhe o resumo produzido pelo coletor e preserve recibos e relatórios brutos em armazenamento de acesso controlado. Encerre a VM após a coleta.

## Cobertura adicional

Para qualificar a pilha de referência completa FastAPI/PostgreSQL, repita o ensaio em outra série com `lab/reference_api/README.md`, `lab/reference_api/install.sh` e `lab/api_vm_acceptance.py`. Ela acrescenta concorrência, idempotência, falha de provedor, isolamento e restauração lógica de nove tabelas. O driver de frota tem pré-requisitos de inscrição e grupos. Registre os testes de banco à parte. Avaliar alertas de detecção requer eventos autorizados, relógios comparáveis e evidência do alerta correspondente. Avaliar OpenSCAP requer datastream aplicável à distribuição e versão, ID do perfil e hash. Resultados de outro SO ou de versões anteriores ficam no histórico.

### Detecção sem tentativas contra uma conta

Em cada fase com API, `deteccao.py` entrega a mesma sequência de registros SSH fictícios às implementações do sensor e do Controller em bancos temporários. Uma falha isolada deve produzir zero alertas de rajada, cinco falhas devem produzir um alerta, e a reentrega do mesmo lote deve manter um alerta. É um ensaio do reconhecimento e da deduplicação. A origem é uma fixture de journal. Transporte entre máquinas, notificação ao operador e latência de uma detecção real exigem medições próprias.

### Criar a VM em um host Debian amd64

O kit inclui um adaptador para o criador QEMU do projeto. O Python do host precisa das dependências de desenvolvimento do Guardian, e o sistema precisa dos executáveis qemu-system-x86_64, qemu-img, genisoimage, ssh, ssh-keygen e dpkg-architecture. Use a imagem conferida contra o manifesto deste kit. Exemplo, a partir da pasta do kit:

```bash
python3 criar_vm.py --projeto "$HOME/server-guardian" --imagem "$HOME/Downloads/debian-13-genericcloud-amd64.qcow2" --estado "$HOME/guardian-lab/rodada-01"
```

O SSH é encaminhado para 127.0.0.1:32415. A identidade está no arquivo transport da nova pasta de estado. A chave pública do host prevista já está em known_hosts dessa pasta. Para abrir a sessão:

```bash
LAB="$HOME/guardian-lab/rodada-01"
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$LAB/known_hosts" -i "$LAB/transport" -p 32415 tester@127.0.0.1
```

Na próxima versão, use uma nova pasta de estado e guarde o JSON de cada rodada. Compare sempre os resultados pós-reboot com a baseline com aplicação da própria rodada. Preserve também diferenças inconclusivas, indisponibilidade de espelhos e IDs de testes executados pelo Lynis.

A API simplificada roda na conta tester apenas nesta VM descartável e usa o mesmo conjunto de permissões nas quatro fases. A unidade define NoNewPrivileges. Uma implantação de aplicação real deve usar uma identidade de serviço própria e exige outro ensaio. O teste de restore verifica o backup lógico da tabela da fixture em um destino independente em memória. Recuperação de desastre e restauração do servidor inteiro têm critérios diferentes.

### Relatórios para compartilhar

Gere Markdown com `python3 relatorio.py comparacao.json > RESULTADOS.md`. Para HTML autocontido, se houver Pandoc, execute `pandoc --standalone --metadata title="Ensaio do Server Guardian" --metadata lang=pt-BR RESULTADOS.md -o relatorio.html`. A identidade do produto no JSON contém os hashes do runtime e a versão de catálogo instalados. O kit não publica resultados em serviços externos.

Para medir a composição dos blocos históricos no Debian CLI, incluindo o ramo sem aplicação, o endurecido e as duas formas de recuperação, consulte o [roteiro experimental do Guardian Labs](../../../companies/labs/sectors/validation/debian13/README.md).
