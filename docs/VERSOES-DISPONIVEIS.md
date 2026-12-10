# Somente a versão atual — Debian 13

O repositório mantém uma única árvore de código atual, compartilhada pelos perfis Debian 13 CLI e GUI. Ubuntu está preservado no código, com testes pausados.

[Baixar o código atual da main](https://github.com/everton-andrade/server-guardian/archive/refs/heads/main.zip), ou:

```bash
git clone --depth 1 https://github.com/everton-andrade/server-guardian.git
cd server-guardian
python3 guardian-setup.py
```

O ZIP automático do GitHub contém código-fonte; não é um instalador com manifesto de release. Para começar sem alterar o sistema, siga [o teste em uma máquina](TESTE-UMA-MAQUINA.md). A distribuição por pacote continua exigindo geração de manifesto e as validações da entrega.

Os 12 ZIPs de versões anteriores foram removidos da árvore atual e preservados em arquivo local com hashes. Os relatórios em `docs/qualifications` conservam a rastreabilidade histórica e não homologam automaticamente o código atual. Não reutilize links antigos de downloads como recomendação de versão atual.

A dev.9 possui [validação local de Commerce e preparação de réplicas](qualifications/commerce-replicas-20261210/RESULTADOS.md). Cobrança é simulada; preparação de disco não comprova boot. Os testes nativos anteriores continuam vinculados às suas fontes originais.

[Como funciona o CI enxuto](CI-ENXUTO.md) · [Escolher como testar](../TESTAR.md).
