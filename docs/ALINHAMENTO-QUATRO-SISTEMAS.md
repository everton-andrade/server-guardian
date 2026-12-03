# Uma versão, quatro sistemas

A entrega em desenvolvimento é identificada por `release/product.json`. Confira-a com:

```bash
python3 guardian-version.py
```

O mesmo número e `runtime_sha256` precisam aparecer no Controller e no Agent dos quatro perfis: Debian 13 GUI/CLI e Ubuntu 24.04 Server/Desktop. Esse identificador mede arquivos do produto; não substitui assinatura, evidência de teste ou confiança na origem.

## Instalação local com menos passos

Na pasta extraída, execute primeiro:

```bash
python3 guardian-setup.py
```

O diagnóstico explica os pré-requisitos. Prepare as dependências indicadas e repita a consulta. Quando aparecer “Pronto para instalar”:

```bash
python3 guardian-setup.py install --confirm
```

O componente local é instalado, sem aplicar ajustes de segurança. Não há senha padrão. Depois siga [o primeiro ciclo em uma máquina](TESTE-UMA-MAQUINA.md), a partir da preparação da identidade. Controller/Agent para frota continuam usando seu [guia próprio](TESTE-VARIAS-MAQUINAS.md) e o instalador transacional de releases.

## Como uma versão é aceita

A política comum está em `release/acceptance-policy.json`. Cada perfil exige instalação, diagnóstico, cinco controles, persistência, rollback com reboot, atualização/rollback do programa, identidades preservadas, rejeição de replay, recibos e API/PostgreSQL. Desktop acrescenta login, editor, navegador, rede, impressão e reprodução de áudio. A frota exige máquinas distintas, identidades fixadas, isolamento entre grupos e tratamento de Agent indisponível.

Cada relatório deve identificar a fonte executada, os boots e arquivos de evidência com SHA256. A matriz recusa relatórios ausentes, código diferente ou escopo incompleto:

```bash
python3 guardian-acceptance.py release/acceptance-results
```

Para apenas listar pendências:

```bash
python3 guardian-acceptance.py release/acceptance-results --allow-pending
```

`--allow-pending` não autoriza publicação. A publicação automática de tags `v*` usa o comando sem essa opção. Os hashes conferem a integridade dos arquivos locais; um responsável ainda precisa revisar a origem das evidências e suas assinaturas. Um relatório sintético de teste do validador não homologa uma VM.

## Atualizar um controle que já está aplicado

Veja [a migração preservando a proteção](MIGRACAO-CONTROLES.md). Esse caminho atualiza a declaração e a propriedade da transação sem restaurar valores fracos no meio da migração. A restauração solicitada depois continua tendo o efeito e os requisitos do backup original.

## Empacotamento

`bash hardening/package.sh` empacota uma revisão já commitada. Downloads históricos ficam no Git, fora do novo ZIP de instalação; cada ZIP contém apenas um manifesto. Mudanças ainda não commitadas não entram no pacote.

A identificação comum não torna antigas qualificações automaticamente válidas. Os pacotes Debian anteriores e os relatórios Ubuntu já publicados permanecem vinculados às fontes originais.
