# Atualização pelo usuário: relatório legível

Esta atualização melhora somente o relatório do Controller: estados em português, contagem das máquinas por situação e correção do rótulo de fila quando todas as máquinas já estão restauradas. O JSON mantém schema_version 1, os campos existentes e seus valores técnicos. No cenário totalmente restaurado, o status passa corretamente a restored em vez do rótulo incorreto recovered_with_queued_peers. O journal, as identidades e as evidências não são migrados nem substituídos.

Não é necessário reinstalar o Agent ou o broker para usar esta melhoria. O protocolo assinado e a execução privilegiada não mudaram.

## Atualizar uma instalação existente

Verifique a origem e a integridade do novo pacote e extraia em uma pasta nova. Não extraia sobre o diretório de estado nem sobre releases já instaladas. Agende uma janela sem operações em andamento.

```bash
SG_PREFIX="$HOME/.local/share/sg-controller"
SG_ANTERIOR=$(readlink -f "$SG_PREFIX/current")
"$SG_ANTERIOR/venv/bin/python" "$SG_ANTERIOR/src/guardian-install.py" \
  --prefix "$SG_PREFIX" install --source /CAMINHO/NOVA-PASTA/server-guardian --role controller
```

O instalador já instalado prepara a nova versão, confere o manifest, verifica a inicialização e troca current. O estado deve continuar fora de releases. Depois execute o programa pela versão ativa, não pelo código da pasta antiga:

```bash
SG_ATUAL=$(readlink -f "$SG_PREFIX/current")
"$SG_ATUAL/venv/bin/python" "$SG_ATUAL/src/guardian-install.py" --prefix "$SG_PREFIX" status
"$SG_ATUAL/venv/bin/python" "$SG_ATUAL/src/guardian-ops.py" \
  --state "$HOME/.local/state/sg-operacao-01" relatorio
```

Abra o result.html gerado no diretório da operação. Para voltar somente o código:

```bash
"$SG_ATUAL/venv/bin/python" "$SG_ATUAL/src/guardian-install.py" --prefix "$SG_PREFIX" rollback
```

A volta de código não restaura dados antigos. Uma falha de integridade deve manter a versão anterior ativa. Se houver ativação pendente, use status/recover conforme ATUALIZAR.md antes de outra tentativa.

## Ensaio reproduzível

lab/user_update_acceptance.py recebe --old e --new (ZIPs), --operation (histórico real copiado por SQLite backup), --controller-state (identidade de laboratório) e --output (diretório novo). O ensaio usa caminhos com espaços, instala a versão anterior, rejeita um pacote corrompido, aplica a melhoria com o instalador antigo, confere os dados, testa comunicação assinada com um Agent antigo em processo separado, reverte o código, reaplica a melhoria e repete a atualização para conferir idempotência. Arquivos privados ficam somente em private; exporte apenas reports.
