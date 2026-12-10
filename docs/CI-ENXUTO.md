# GitHub enxuto, sem recursos pagos

## Rotina

- Um único job em runner padrão `ubuntu-24.04`, com Python 3.13. Isso testa a aplicação; não equivale a homologação do SO Ubuntu ou do Debian nativo.
- Push na main ou pull request para main dispara testes das áreas conhecidas, sempre com guards de segurança. Mudança desconhecida ou referência indisponível provoca suíte completa.
- Mudanças somente de Markdown/docs não iniciam o CI cotidiano. Elas continuam sujeitas aos verificadores da entrega; código executável dentro de docs não deve ser tratado como produto homologado por essa dispensa.
- Uma execução nova cancela a antiga da mesma branch/PR. Limite de dez minutos por job. Não existe garantia de duração; o limite interrompe e reprova uma execução excedida.
- Checkout raso da revisão atual e busca somente da referência de comparação. A validação completa mantém acesso ao histórico quando seus contratos antigos o exigem.
- Sem PostgreSQL, auditoria root, VMs, cache do Actions ou upload de artefato no fluxo cotidiano.
- Todos os jobs são bloqueados se o repositório ficar privado, evitando migrar silenciosamente este projeto para uso de minutos privados. Isso não altera orçamento/assinatura de toda a conta GitHub.

São um job automático em lugar dos sete jobs iniciais anteriores: redução de cerca de 86% na quantidade inicial de jobs, não uma medição equivalente de minutos ou dinheiro.

## Validação completa e entrega

O workflow completo é manual ou iniciado por tag `v*`; usa Python 3.13 e o serviço PostgreSQL real. Instalação privilegiada em runners descartáveis depende de opção manual explícita e continua preservando verificações e rollback. Não chamar isso de reboot/homologação nativa.

Empacotamento precisa de opção manual ou tag; artefato transitório é retido por um dia. Publicação por tag conserva o gate de aceitação nativa do runtime exato e a assinatura existente. Não publicar uma versão só para obter checks verdes: evidência pendente continua pendente.

Os validadores de evidências históricas foram mantidos em `lab/verify-archived-evidence.sh`. Eles exigem o arquivo local original (com `release/artifacts` e `release/downloads`), sem baixar ZIPs antigos a cada push:

```bash
bash lab/verify-archived-evidence.sh /CAMINHO/DO/ARQUIVO
```

Execute no ambiente de testes preparado, com dependências existentes. Os verificadores não iniciam VMs. Ubuntu parcial continua parcial, mesmo que hashes históricos sejam válidos.

## Arquivos e histórico

Nenhum disco de VM estava versionado. Doze ZIPs históricos somavam 67,7 MiB; eles e seus manifests foram arquivados fora do repositório e removidos da árvore atual. Novos ZIPs nessas pastas e formatos comuns de VM estão no `.gitignore`.

Nesta manutenção foi produzido um `history.bundle` verificável e um manifesto SHA256 dos arquivos históricos, fora do código. O ambiente pode ser apagado: copie esse backup para armazenamento sob seu controle se precisar conservá-lo.

Remover arquivos da árvore atual reduz o conteúdo dos próximos clones rasos, mas não apaga os objetos Git antigos. Um repositório literalmente com um único commit exige substituir o histórico publicado, atualizar os demais refs e ajustar clones existentes. Esse procedimento é separado de uma limpeza normal e não é requisito para custo zero de Actions em runner padrão público.

Não acrescentar cópias de versões anteriores a cada entrega. Os relatórios históricos permanecem como evidência; não são versões alternativas recomendadas para instalação.
