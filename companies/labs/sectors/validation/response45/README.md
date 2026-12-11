# Exercício Debian e Guardian Response

O catálogo da Guardian Pentest contém 36 cenários defensivos em nove famílias e nove exercícios de resposta. O Labs compara os mesmos estímulos em três fases. A medição da API usa pedidos fictícios, autenticação e SQLite. O ensaio de resposta usa uma bancada SQLite separada com clientes, estações, decisões e confirmações fictícias. Os testes de contrato exercitam também as implementações do produto com transporte de Agent sintético.

## Reproduzir

Use uma VM descartável Debian 13 CLI com acesso pelo console e a conta de laboratório `tester`. Prepare a API conforme o [protocolo da fixture](../../../../../docs/lab/ensaio-debian13/PROTOCOLO.md). O serviço `guardian-fixture` deve estar ativo, com 100 pedidos em loopback. Comece com a árvore de código em `/opt/guardian-bench/server-guardian` e o broker ainda ausente. Instale os requisitos de teste da Platform e do Labs na VM. Use o Python desse ambiente em todos os comandos. Reserve um diretório externo à VM para as evidências.

Na raiz do projeto, consulte o catálogo e meça o sistema inicial.

```sh
cd /opt/guardian-bench/server-guardian
export PYTHONPATH="$PWD:$PWD/tools:$PWD/sg-module00-controller-agent-v0.1${PYTHONPATH:+:$PYTHONPATH}"
python3 -m companies.pentest catalogo
suite=companies.labs.sectors.validation.response45
python3 -m "$suite.fase" "$HOME/antes"
python3 tests/response/retomada.py preparar "$HOME/caso-do-reboot"
```

Guarde a saída JSON da preparação como `r9-antes.json`. Guarde o diretório `antes` completo. O script de medição continua os demais ensaios se um componente falhar e retorna código diferente de zero quando alguma etapa fica inconclusiva. Cada fase requer um diretório novo.

1. **Guardian ativo.** Instale o broker homologado com `sudo bash hardening/install.sh`. Como `tester`, execute `python3 docs/lab/ensaio-debian13/catalogo.py apply`. Registre a saída em `aplicar.log` e reinicie a VM. Após reconectar e restabelecer o ambiente Python acima, execute o mesmo utilitário com `rebooted` e guarde a saída em `persistencia.log`. Execute `python3 tests/response/retomada.py conferir "$HOME/caso-do-reboot"` e guarde `r9-ativo.json`. Execute `python3 -m "$suite.fase" "$HOME/ativo"`.
2. **Rollback.** Com a identidade original de teste, use `catalogo.py rollback`, guarde `rollback.log` e reinicie novamente. Após reconectar, rode `catalogo.py restored` e guarde `restaurado.log`. Repita a conferência de retomada, salvando `r9-revertido.json`, e execute `python3 -m "$suite.fase" "$HOME/revertido"`. O rollback restaura os valores dos controles alterados. O software instalado continua disponível para verificação.
3. **Interface gráfica.** No clone Debian com XFCE e X11 ativos como `tester`, execute `python3 -m "$suite.gui"` e guarde `gui.json`. O ensaio lê o inventário de inicialização e valida uma entrada oculta e inerte em uma pasta temporária.
4. **Isolamento adicional.** Execute `python3 tests/response/retomada.py isolar "$HOME/dois-controllers"` uma vez com um caminho novo e guarde `isolamento.json`. Os Controllers têm identidades, sessões e bancos separados. Preserve apenas o resumo público.
5. **Relatório.** Reúna os diretórios das fases e os arquivos indicados sob um diretório de evidências. Execute `python3 -m "$suite.relatorio" CAMINHO_DAS_EVIDENCIAS`. Abra `relatorio.html` ou leia `resultado.json`. A matriz aponta os testes exatos, o estímulo e o alcance de cada medição.

A prova de autorização entre organizações também exercita a Platform com duas máquinas de mesmo nome. O cenário R9 conserva um caso aberto através de dois reboots reais. O teste de integridade entrega telemetria sintética ao Response, verifica o alerta e depois inspeciona os bytes e permissões da fixture. O tempo por etapa inclui a execução do laboratório. Para avaliar atendimento ao cliente em produção ainda é preciso medir latência do Agent real, tempo de decisão humana e restauração autorizada via broker.

Para repetir a verificação independente da Audit, guarde os recibos públicos após `catalogo.py restored`. Como `tester`, na VM, o comando abaixo cria o pacote de evidências deste catálogo. O estado do Controller contém material privado, por isso a seleção inclui apenas sua identidade pública. Copie o pacote junto às fases e use o verificador a partir da raiz do código antes de gerar o relatório.

```sh
(cd "$HOME/bench-transactions" && tar czf "$HOME/recibos-publicos.tar.gz" \
  SG-*-status.json SG-*-rebooted.json SG-*-restored.json \
  SG-*-apply.json SG-*-rollback.json pin.json controller/identity.json)
python3 -m companies.audit.sectors.debian_security.recibos_labs CAMINHO_DAS_EVIDENCIAS > CAMINHO_DAS_EVIDENCIAS/assinaturas.json
```

A seleção acima pressupõe pelo menos um controle alterado e revertido. Em máquina já conforme, arquive apenas os recibos existentes. O verificador compara assinaturas, operação, transação, boot e valor restaurado. A confiança na identidade inicial depende do transporte fixado ao preparar a VM.

## Recuperação da loja

Na raiz do checkout execute `python3 -m companies.labs.sectors.validation.response45.recuperacao_loja`. O JSON compara seis situações sobre 100 pedidos descartáveis. Uma API HTTP local verifica o conteúdo antes da falha, após a falha e ao final. O Labs compara os hashes com o manifesto inicial e conta as escritas na retentativa. O executor, a autorização e a perda de confirmação pertencem ao laboratório. O tempo registrado cobre a conferência local e não representa um prazo de atendimento ao cliente.

Para uma campanha exclusivamente Debian CLI, omita a etapa gráfica e acrescente
`--somente-cli` ao comando do relatório. As três fases, os recibos, a API e o
caso de retomada continuam sendo exigidos. O relatório identifica o ambiente.
