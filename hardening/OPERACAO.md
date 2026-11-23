# Operação de ponta a ponta

O comando guardian-ops.py reúne as interfaces existentes. Não modifica criptografia, broker, contratos de controle nem regras de reboot. O estado pertence a uma operação privada do Controller; nenhuma chave privada é copiada para relatórios.

## Instalar e preparar confiança

No Controller, descompacte o ZIP e execute `bash tools/install-controller.sh`. Python com venv e acesso ao PyPI são necessários. Ative `.controller-venv/bin/activate`.

Em cada VM Ubuntu/Debian, siga a instalação do Agent e o cadastro de confiança descritos em [FROTA.md](FROTA.md), e instale o broker com `sudo bash hardening/install.sh`. Use a identidade pública do Controller para o enrollment existente. Compare a chave SSH e as identidades por canal confiável. O instalador não aceita chaves de host automaticamente. Preserve acesso ao console administrativo.

Prepare o grupo conforme FROTA.md/CONTROLES.md, com registro de destinos e bloco hardening contendo broker_pin e controller_state para cada VM. Use caminhos absolutos, inclusive nos arquivos de credenciais de probes. O grupo inicial pode conter máquinas já cadastradas ou um registro vazio exato `{"schema_version":1,"targets":[]}`. Neste último caso cadastre ao menos uma VM antes de auditar. Não reutilize grupos com identidades ainda não verificadas.

## Executar

Na raiz do pacote, com o ambiente do Controller ativo:

```bash
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" iniciar /caminho/grupo.json
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" cadastrar
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" auditar
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" planejar SG-03-KPTR
```

O cadastro adicional é opcional e reutiliza a auditoria assinada do assistente existente. Configure o pin do broker dessa nova VM no group.json privado antes de planejar hardening. O planejamento faz uma nova auditoria; falhas impedem criar o plano. Examine plan.json: destinos, piloto, efeito, valores iniciais e verificações. A aprovação usa o plan_hash exato:

```bash
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" aplicar --approve HASH_EXATO_DO_PLANO
```

Aplicar com aprovação incorreta não executa o broker. A validação existente rejeita plano alterado ou configuração divergente. Repetir aplicar retoma a operação registrada, não cria um lote novo. O primeiro destino pode parar em pending_reboot, com saída 2: isso é pendência, não aprovação final nem autorização para avançar as demais VMs.

Reinicie a VM indicada pelo acesso administrativo existente, fora do broker. Depois:

```bash
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" verificar
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" aplicar --approve HASH_EXATO_DO_PLANO
```

A reconciliação existente verifica persistência e saúde. Continue somente quando o estado autorizar. O painel já existente em FROTA.md continua disponível com login e permissões próprios; esta entrega não cria uma segunda interface web.

## Recuperar e apresentar

```bash
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" recuperar --confirm
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" verificar
python guardian-ops.py --state "$HOME/.local/state/guardian-demo" relatorio
```

A recuperação usa apenas transações que pertencem ao plano e cuja decisão era apply. Máquinas ainda na fila e políticas preexistentes observadas não recebem rollback. Cada recibo verificado é salvo antes da próxima tentativa. Falhas interrompem a sequência, conservando dados para recuperação local e reconciliação. Se exigir reboot, reinicie e verifique novamente. Recuperar configurações não apaga nem restaura bancos de aplicações.

Para um novo plano de manutenção, use um novo diretório de estado e preserve o anterior como histórico. As identidades do Controller e dos Agents continuam sendo as mesmas.

Abra result.html; result.json oferece o mesmo resumo para automação. O journal, audit.json, plan.json e recovery.json guardam o contexto detalhado privado. Não publique a pasta inteira de estado. O resumo final omite credenciais e detalhes arbitrários dos destinos. Um lote recuperado com pares na fila pode permanecer pausado: não é um rollout concluído.

Esta primeira integração não implementa atualizador remoto assinado, descoberta automática de aplicações ou nova política de suporte. A instalação inicial de Agents e a confirmação de confiança permanecem procedimentos explícitos. Os testes anteriores de reboot/backup continuam válidos para suas versões e cenários; a nova CLI requer seus próprios resultados de aceitação.
