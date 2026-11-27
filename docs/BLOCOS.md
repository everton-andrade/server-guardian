# Blocos selecionáveis e impacto no usuário

Use a raiz do código e o ambiente Python preparado conforme INICIO-RAPIDO.md:

```bash
python3 guardian-blocos.py listar
python3 guardian-blocos.py selecionar --bloco kernel-completo
python3 guardian-blocos.py selecionar --bloco arquivos-compartilhados --evitar senhas
```

A saída padrão é humana; `python3 guardian-blocos.py --json listar` produz JSON. A seleção e listagem são locais e não aplicam hardening.

## Estado implementado

Nove blocos no catálogo `blocks/catalog.json`. Quatro são seleções/composições dos cinco controles já registrados: kernel-diagnostico (DMESG/KPTR), arquivos-compartilhados (HARDLINKS/FIFOS), dumps-privilegiados (SUID-DUMPS) e kernel-completo (dependências dos três). A seleção expande dependências e executa a deduplicação de IDs; IDs diferentes que disputam um recurso são recusados. O catálogo não copia parâmetros nem valores dos controles: os obtém do catálogo aprovado existente.

Senhas, SSH, rede, logs e contas de serviço aparecem como experimentais, com efeito e justificativa, mas sem executor liberado nessa interface. O ensaio antigo de senhas Ubuntu/Debian compartilha um experimento com firewall/SSH. Para Rocky 10.3 há um [ensaio independente de senhas](ROCKY-SENHAS.md), limitado ao perfil authselect local e com impacto em novas trocas, inclusive pelo root. Ele não é chamado silenciosamente quando se seleciona senhas; a integração autorizada na produção continua pendente. A refatoração de todo o repositório ainda não está concluída.

## Impactos

Direto no usuário: muda senha, login ou outra interação cotidiana. Direto no operador: muda acesso administrativo, logs ou diagnóstico. Indireto nas aplicações: pode alterar comunicação, permissões, IPC, disponibilidade ou comportamento. Não existe promessa de impacto zero. O filtro --evitar recusa a seleção inteira, inclusive dependências, se alguma área excluída for afetada; não retira parte do bloco silenciosamente.

Uma contribuição declara efeitos explícitos, justificativa, controles e dependências. Campos de comando/executor são recusados. Isso organiza a experiência; autorização continua nos controles, assinaturas, políticas e broker existentes.

## Planejar e executar um passo

Utilize um grupo já configurado conforme hardening/CONTROLES.md:

```bash
python3 guardian-blocos.py planejar --bloco kernel-diagnostico \
  --controle SG-03-DMESG --grupo grupo.json --journal estado/operacao.sqlite \
  --output estado/plano-dmesg.json
python3 guardian-blocos.py executar estado/plano-dmesg.json \
  --grupo grupo.json --journal estado/operacao.sqlite --confirm
```

Planejar consulta o estado real dos alvos via mecanismo existente. Nos blocos com vários controles, --controle escolhe um dos passos apresentados na seleção. Executar delega a control_plans.run_plan, que valida plano, identidade, configuração, aprovação e saúde; mantém piloto e estados de reboot/recuperação existentes. Um passo pendente deve ser resolvido antes de avançar. Não há transação atômica de todos os blocos nem nova política de rollback global. A reconciliação/recuperação permanece no CLI existente; nenhuma verificação foi retirada para encurtar código.

## Código compartilhado

Os quatro experimentos scap_*_trial.py usam lab/private_journal.py para gravação de journal: arquivo temporário exclusivo, modo0600, fsync, substituição atômica e fsync do diretório. O diretório precisa ser privado e do usuário corrente; symlinks são recusados. Copie esse helper junto dos scripts no laboratório. Autorização, criptografia, replay e evidências assinadas não foram modificados.

## Redução de espaço

Nesta etapa foram removidos aproximadamente608MiB de distribuições/dados reproduzíveis de scanners pausados. Relatórios e metadados de versões/hashes foram mantidos. A cadeia Ubuntu e os backups permanecem preservados enquanto a retenção de checkpoints não for definida. A estimativa real de uma VM atual independente foi983MiB, com comparação lógica aprovada; a promoção não foi feita por falta de espaço para guardar também todo o histórico durante a troca.

## Validação desta etapa

1.494 testes aprovados e três ignorados em cada Python3.10/3.12/3.13. Em VM Ubuntu: journal compartilhado e rollback de permissões em log isolado, preservação de evento acrescentado, reinicialização e sete verificações da API. O novo frontend gerou um plano real para HARDLINKS e concluiu execução em modo observe, com controle já conforme, usando broker registrado. Isso não representa nova aplicação/homologação dos cinco controles por esta interface. Os quatro experimentos não foram reaplicados integralmente nesta refatoração.
