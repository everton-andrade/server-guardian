# Aplicação do hardening em três modos

Estes modos aplicam controles já integrados; não instalam pacotes do Ubuntu nem liberam experimentos. A instalação e atualização do Controller/Agent continuam em `guardian-install.py`. O ponto de entrada das campanhas é `guardian-executar.py`.

| Modo | Unidade revisada e aprovada |
|---|---|
| `passo-a-passo` | Um controle |
| `blocos` (padrão) | Um bloco, sem repetir controles compartilhados |
| `completo` | Todos os controles dos blocos selecionados |

A execução é sequencial. Um bloco não é uma transação atômica: o mecanismo existente mantém backup, recibos e recuperação por controle. “Completo” não inclui blocos experimentais, não dispensa autorização nem aplica em paralelo. Os cinco controles integrados são recursos sysctl independentes; novas contribuições devem declarar dependências corretamente.

## Utilização

Use um grupo já cadastrado com identidades e chaves SSH verificadas, configuração dos brokers e verificações da aplicação. Preserve acesso administrativo ao console. A campanha cria um diretório novo e privado; não reutilize o diretório de outra operação.

```sh
python3 guardian-executar.py --state "$HOME/.local/state/guardian-campanha" iniciar /caminho/grupo.json --modo blocos --bloco kernel-completo
python3 guardian-executar.py --state "$HOME/.local/state/guardian-campanha" preparar
```

Revise os planos indicados em `active.plans`, seus impactos e o valor `active.approval`. Copie esse valor no comando seguinte:

```sh
python3 guardian-executar.py --state "$HOME/.local/state/guardian-campanha" executar --approve HASH_DA_ETAPA_REVISADA
```

Para mudar de modo, inicie **outra campanha** substituindo `--modo blocos` por `--modo passo-a-passo` ou `--modo completo`. É possível repetir `--bloco` e usar `--evitar acesso`, por exemplo. Não execute campanhas concorrentes sobre os mesmos recursos.

Se houver `pendente_reboot`, reinicie as máquinas pendentes pelo acesso administrativo e confira:

```sh
python3 guardian-executar.py --state "$HOME/.local/state/guardian-campanha" verificar
python3 guardian-executar.py --state "$HOME/.local/state/guardian-campanha" relatorio
```

Se voltar a `aguardando_aprovacao`, revise a nova aprovação para avançar às máquinas ainda na fila. Se voltar a `a_preparar`, prepare e aprove a próxima unidade. Planos novos são criados somente nesse momento, para não aprovar valores antigos após um reboot. O programa não reinicia automaticamente o cliente.

## Falhas e resultados

- Recusa no planejamento: registra `ignorado/preflight_denied`. Não afirma que uma recusa de autorização significa sistema incompatível. Um grupo que tenha uma máquina incompatível pode impedir o plano daquele controle para o grupo inteiro; separe grupos por compatibilidade.
- Pré-verificação falhou antes de qualquer alteração: registra `ignorado`; pode continuar em controles independentes.
- Falha após tentativa de alteração: o executor existente tenta rollback. Só pode continuar depois da restauração e das verificações de saúde; um recibo de rollback isolado não basta.
- Recuperação dependente de reboot não permite continuar sem confirmação. O executor pode registrá-la como pendência de reconciliação; a campanha a trata conservadoramente como `interrompido` até verificação. Resultado desconhecido, perda de comunicação ou recuperação malsucedida também interrompem novas alterações. Se restarem planos não tentados após uma interrupção, preserve a campanha e prepare uma nova seleção após a recuperação administrativa; não há retomada automática desse caso.
- Dependência não verificada: ignora os controles/blocos dependentes.
- Processo interrompido: o registro de intenção impede repetir `executar` às cegas. Use `verificar`; se faltar evidência conclusiva, preserve o estado para recuperação administrativa pelo mecanismo existente.

`verificado` e `ja_configurado` são resultados bem-sucedidos. Depois de uma recuperação externa, execute `verificar`: campanhas concluídas também são reconciliadas novamente. `recuperado` só aparece quando as restaurações e a saúde da aplicação foram confirmadas; uma observação antiga não basta. Itens ignorados ou revertidos produzem `concluido_parcialmente`, nunca sucesso completo. O código de saída é 2 para resultado parcial, pendente ou interrompido. Uma campanha interrompida não é reiniciada automaticamente.

O relatório humano fica em `report.html`; o estado para máquinas, em `campaign.json`. Os planos e recibos continuam nos arquivos da unidade e no diário SQLite da operação. Não apague esses arquivos para “tentar de novo”. A interface web anterior continua usando seu fluxo existente; os três modos estão disponíveis nesta entrada CLI.

## Validação e limites

As campanhas reutilizam `create_plan`, `run_plan` e `reconcile`; não substituem criptografia, autorização, broker ou verificações de persistência. Os testes automatizados desta camada verificam ordenação, aprovação, falhas, avanço e retomada. Esses testes não constituem homologação nativa. Uma rodada separada no Debian 13 por terminal confirmou os três modos, com 18 reboots reais incluindo falhas induzidas; veja [resultados e limites](RESULTADOS-DEBIAN13-MODOS.md). Uma rodada posterior confirmou o modo completo no perfil Debian 13 + GNOME emulado; veja [resultado Desktop e limites](RESULTADOS-DEBIAN13-DESKTOP.md). Ubuntu Desktop permanece pendente.

O perfil Debian 13 + GNOME emulado concluiu o ciclo nativo do modo completo. Próximos: Ubuntu Desktop 24.04, Linux Mint 22.x e Windows 11. A validação por terminal e a validação gráfica têm evidências e limites próprios.
