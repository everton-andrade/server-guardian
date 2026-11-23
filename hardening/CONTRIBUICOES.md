# Contribuições externas e evolução do índice Lynis

Este documento registra a rodada histórica dos controles 1.0.0 em runtime. A evolução 1.1.0 com persistência está em [PERSISTENCIA.md](PERSISTENCIA.md). Os resultados Lynis abaixo não são uma nova medição da versão persistente.

Esta rodada simula um colaborador que entrega hardening sem desenvolver o núcleo privilegiado. As contribuições são SG-03-KPTR, SG-03-FIFOS e SG-03-SUID-DUMPS. Cada uma foi criada pelo comando contribute_control.py e registrada em um commit contendo somente a declaração JSON. A identidade de autoria continua sendo a do trabalho local; não foi atribuída a uma pessoa externa fictícia.

## O que o colaborador entrega

Para um sysctl inteiro reversível, o colaborador informa identificador, parâmetro, valor, descrição, risco e justificativa. O template fornece o contrato comum. Antes de enviar, ele revisa as versões declaradas e executa o validador e os testes comuns. O [guia de contribuição](../controls/CONTRIBUTING.md) contém os comandos.

O colaborador não recebe chaves do Controller, não escreve uma implementação própria de criptografia ou rollback e não precisa editar o painel para cadastrar o controle. Novas famílias, como arquivos e serviços, continuam exigindo desenvolvimento e revisão do executor pelo mantenedor. Uma declaração não concede autorização para executar shell.

O mantenedor revisa os riscos, executa a homologação nas VMs descartáveis, verifica as assinaturas dos recibos e incorpora as evidências públicas ao release. Os jobs de contribuição no GitHub não recebem segredos. Regras de revisão, proteção de branches e chaves de publicação precisam ser configuradas no repositório do proprietário.

## Dificuldades encontradas e corrigidas

O diagnóstico legado tinha uma condição específica para reconhecer um único controle executável. Agora consome os metadados aprovados dos parâmetros que já conhece, mantendo suas restrições de aplicabilidade. A lista do protocolo legado não foi ampliada implicitamente. O catálogo de execução e o painel apresentam todos os controles declarados.

A aceitação no laboratório permitia testar apenas o catálogo inteiro e tinha um controle fixo nos testes de grupo e aplicação. Agora recebe a contribuição escolhida. É possível agrupar várias declarações na aceitação e na medição do índice. O primeiro controle escolhido na aceitação também passa pelos cenários de grupo; os testes de interrupção e aplicação recebem o identificador separadamente.

O teste comum de adulteração pressupunha que todo controle desejava um valor diferente de zero. A contribuição SUID-DUMPS revelou esse problema no teste. A adulteração agora sempre modifica o valor, incluindo controles cujo valor desejado é zero.

O coletor inicial de medição omitia a identidade pública do Controller ao conferir o recibo remoto de rollback. A restauração foi realizada pelo broker; a coleta foi corrigida e os recibos genuínos foram obtidos do journal e verificados. A rodada individual KPTR não informa uma auditoria integral após rollback que não foi executada.

## Conflitos e comportamento do operador

Outro identificador para o mesmo parâmetro é recusado. Alterações em um controle existente precisam de versão maior que a do catálogo de referência. O CI compara as propostas com a base do pull request. Um identificador não pode ser reaproveitado para outro recurso.

Uma nova leitura assinada antes da aplicação identifica valores alterados depois do plano. Nessa situação o Controller pausa antes da escrita, conserva as demais VMs na fila e registra um motivo legível. A verificação de valor inicial do broker continua protegendo a janela entre a leitura e a escrita. O operador deve identificar quem administra o parâmetro e gerar um novo plano após a revisão.

O leitor de configurações persistentes encontrou nos dois Ubuntus a atribuição kernel.kptr_restrict=1 em /etc/sysctl.d/10-kernel-hardening.conf. O controle aplica 2 somente em runtime. O leitor aponta divergências potenciais, mas não resolve precedência, curingas ou gerenciadores externos. Nenhum arquivo da distribuição foi reescrito para forçar concordância. Persistência após reboot requer uma família própria, com backup e homologação de arquivos.

## Como interpretar o resultado

O índice é produzido pelo Lynis original, com a mesma fonte e perfil em cada comparação. Não foi enfraquecida a baseline para divulgar aumento de nota. A aceitação de recuperação é um teste separado: nela o valor inicial é deliberadamente alterado somente dentro de VMs descartáveis para comprovar uma mudança real e sua restauração.

O teste individual KPTR mediu Ubuntu 22.04 de 66 para 66, Ubuntu 24.04 de 67 para 68 e Debian 13 de 66 para 67. O arredondamento do índice pode ocultar a melhora de um teste. O relatório do conjunto identifica as três declarações; seu ganho não deve ser atribuído a uma delas isoladamente.

O conjunto KPTR, SUID-DUMPS e FIFOS mediu Ubuntu 22.04 de 66 para 67, Ubuntu 24.04 de 67 para 68 e Debian 13 de 66 para 67. Não houve novos avisos, novas sugestões, perda de testes executados ou novos testes ignorados nessas comparações. O [resumo para máquina](../controls/benchmarks/contributed-sysctl.json) guarda os valores iniciais, os deltas, os hashes dos arquivos originais e o checksum do artefato de evidências. No Debian, SUID-DUMPS já estava conforme; a execução confirmou esse estado.

Para economizar novas auditorias integrais, o conjunto reutiliza a baseline original da rodada individual. O coletor valida arquivos, fonte, identidade, boot e recibo de restauração. A reutilização é explícita no JSON e pressupõe que o mantenedor não alterou a configuração da VM entre as rodadas. O conjunto executa nova auditoria após aplicar os controles e confirma a restauração de cada valor por recibos assinados. Um índice após rollback só é informado quando uma auditoria desse estado foi realmente executada.

Entre essas rodadas, o instalador atualizou o pacote do próprio broker e seu catálogo para incluir as declarações novas. O smoke test restaurou seu valor inicial. Não foram instalados pacotes do sistema nem alteradas configurações persistentes de sysctl, rede ou serviços de aplicação pelo mantenedor durante essa comparação. O Lynis pode atualizar seus dados de consulta de pacotes durante a auditoria; os resultados são observações do laboratório, não uma garantia causal para outras instalações.

Os arquivos originais do Lynis foram obtidos pelo SSH com chave de host fixada e têm hashes. Eles não são uma atestação de execução do auditor assinada pelo broker. Os recibos das alterações e recuperações são assinados. A comparação de avisos e cobertura não prova ausência de falhas em aplicações; cada cliente precisa cadastrar suas verificações e homologar dependências de depuração, dumps e IPC.
