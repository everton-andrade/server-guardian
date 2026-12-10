# Instalação inicial e ciclo completo — 20/11/2026

O ciclo funcional passou em três VMs criadas com imagens oficiais, sem Guardian ou identidades do projeto previamente cadastrados. O Controller rodou no host do laboratório com uma identidade nova para cada caso; o Agent e o broker foram instalados na VM correspondente. O Controller instalado em diretório novo também foi exercitado no ensaio local anterior, documentado em RESULTADOS-INSTALACAO.md.

| Sistema novo | Instalação e cadastro SSH | Hardening + reboot | Recuperação + reboot | Atualização e rollback de código |
|---|---|---|---|---|
| Ubuntu 22.04.5 LTS minimal | Aprovado | Aprovado | Aprovado | Aprovado |
| Ubuntu 24.04.5 LTS minimal | Aprovado | Aprovado | Aprovado | Aprovado |
| Debian 13 genericcloud | Aprovado | Aprovado | Aprovado | Aprovado |

## Comprovações

- Imagens baixadas dos sites oficiais e conferidas contra SHA-256/SHA-512 publicados. As assinaturas GPG dos arquivos de checksum não foram verificadas independentemente; a origem foi obtida por HTTPS.
- Chaves SSH de host novas geradas no laboratório e injetadas pelo NoCloud antes da primeira conexão. known_hosts foi fixado antes do SSH; não houve aceite automático de host desconhecido.
- Identidades novas de Controller, Agent e broker. O cadastro foi feito por arquivos de registro e enrollment explícito, seguido de inventário assinado pelo transporte SSH. O assistente interativo cadastrar não foi usado nesta matriz.
- Aplicação de SG-03-KPTR 1.1.0, aprovação pelo hash do plano, conferência após reboot, recuperação da configuração e retorno ao valor nativo após outro reboot.
- Seis reboots funcionais de verificação, dois por sistema. A preparação do primeiro caso exigiu reinicialização adicional, fora dessa contagem.
- Atualização do Agent para artefato B controlado, que acrescenta um marcador no módulo Python sem mudar o contrato de estado. Todos os arquivos do estado foram comparados por SHA-256 antes/depois da troca e permaneceram idênticos. Inventário assinado foi confirmado depois da atualização e depois do rollback de código.
- Verificação independente posterior pelos verificadores criptográficos existentes: por sistema, seis recibos de broker e três respostas de Agent distintos, além das respectivas evidências de inventário. Três boot_ids distintos apareceram nas evidências de cada sistema.

As chaves públicas do laboratório acompanham as evidências. Elas permitem conferir as assinaturas do ensaio; não representam uma autoridade comercial de homologação. Chaves privadas, seeds e discos não integram a distribuição.

## Defeito corrigido

A reconciliação podia manter o lote como completed quando os passos ainda conservavam verified_after_reboot, mesmo com o broker informando phase=restoring e reboot_required=true. Um teste reproduziu a falha antes da alteração. O Controller agora marca pending_recovery_reboot e pausa o lote. A situação foi exercitada com recibos reais nos três sistemas, antes do segundo reboot. Criptografia, autorização, proteção de replay, declarações dos controles e execução privilegiada não foram reimplementadas.

## Escopo e limites

A matriz nova cobre KPTR, um destino por grupo e atualizações em janela sem operação simultânea. Ela não repete todos os cinco controles nem os ensaios de PostgreSQL/API do bloco anterior, cujos resultados ficam separados. Não houve migração de schema, corte de energia físico, atualização concorrente com auditoria, novo teste gráfico ou medição de índice Lynis nesta rodada. O marcador B é uma alteração controlada de código, não prova de compatibilidade com mudanças arbitrárias futuras.

O laboratório usa conta administrativa descartável para provisionamento e injeções. Em produção, use conta dedicada e permissões restritas conforme INICIO-RAPIDO.md/FROTA.md. O cadastro de primeira confiança e o grupo continuam explícitos. A atualização não modifica o estado nem atualiza automaticamente o broker privilegiado.

Durante a preparação foram corrigidos o transporte temporário dos pacotes APT e uma interpretação incorreta de término de unidade temporária pelo harness. Agora saída zero explícita e ausência de ativação pendente são exigidas pelo script. Uma nova qualificação recusa diretório de resultados existente; não reaproveita aprovação silenciosamente. A correção de guards do harness tem testes próprios; não altera o caminho funcional instalado no cliente.

Os discos das VMs novas foram desligados e descartados após preservar as evidências para caber no armazenamento do ambiente. Os três discos e identidades do laboratório reutilizável anterior permaneceram intactos. O roteiro lab/fresh_install_acceptance.py permite nova qualificação em outro diretório; lab/verify_fresh_evidence.py confere as evidências publicadas. Não houve publicação remota nem assinatura comercial de release nesta tarefa.
