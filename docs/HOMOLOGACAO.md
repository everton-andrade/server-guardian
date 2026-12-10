# Repetir a homologação do catálogo

Este procedimento cobre o catálogo integrado; não promove blocos experimentais nem constitui certificação CIS. Usa uma VM nova por plataforma, com identidades novas de Agent e broker, cinco recursos em lote, três boots e aplicação sintética. O Controller de laboratório já fixado é reutilizado. Não é uma instalação nova para cada controle ou uma exploração de todos os subconjuntos.

## Preparar o laboratório

Use Linux, QEMU x86_64, `qemu-img`, `genisoimage`, OpenSSH e Python com as dependências do módulo 00 e da aplicação de referência. Prepare um wheelhouse para Python 3.10, 3.12 e 3.13 em Linux amd64, incluindo os lockfiles de `lab/reference_api`. Mantenha dados privados, imagens, chaves, caches e saídas fora do repositório. Não use máquinas de clientes.

O manifesto de QEMU contém caminhos locais, por exemplo:

```json
{"qemu":"/usr/bin/qemu-system-x86_64","qemu_img":"/usr/bin/qemu-img","firmware":"/usr/share/qemu","library_path":""}
```

`genisoimage` precisa estar no mesmo diretório dos executáveis neste preparador. Reserve as portas 18880 e 32331/32332. Pare as VMs antes de restaurar checkpoints. A imagem Rocky exige CPU compatível com x86-64-v3. O runner usa transporte de laboratório para repositórios oficiais, conservando as verificações de assinaturas dos pacotes; imagens são verificadas pelos checksums publicados via HTTPS, sem alegar verificação independente da assinatura do manifesto de imagem.

O Controller indicado precisa corresponder à identidade pública em `controls/homologation/trusted-lab.json`. Essa lista contém somente chaves públicas de laboratório; não autoriza Controllers de clientes. Não copie a chave privada para o Git nem substitua o trust store silenciosamente para fazer uma rodada passar. Se a identidade privada antiga não estiver disponível, planeje uma mudança explícita do conjunto de confiança e conserve a capacidade de verificar o histórico.

## Executar uma plataforma por vez

O ZIP deve ter `release-manifest.json`, como o pacote produzido por `bash hardening/package.sh` a partir de uma revisão Git. Use um diretório de saída novo para cada rodada:

```sh
python3 lab/platform_homologation.py --lab --distribution noble \
  --base-manifest /caminho/qemu.json \
  --artifact /caminho/server-guardian.zip \
  --wheelhouse /caminho/wheels \
  --image-cache /caminho/cache/noble \
  --output /caminho/rodada/noble \
  --controller-state /caminho/privado/controller \
  --alias qual-noble-IDENTIFICADOR-DA-RODADA
```

Repita com `jammy`, `debian` e `rocky`, alterando cache, saída e alias. O exportador espera essas quatro subpastas em `/caminho/rodada`. Não misture pacotes ou altere as fontes de execução durante a rodada. Os alvos são Ubuntu 24.04/22.04, Debian 13 e Rocky 10.3. Versões e distribuições diferentes não são aliases de suporte.

O preparador gera e fixa a chave de host SSH antes da primeira conexão. A conta administrativa ampla existe somente no laboratório para provisionamento e injeção de falhas; não é o contrato de privilégio mínimo da conta de produção.

## Coletar e validar

Depois que as quatro plataformas concluírem:

```sh
python3 -m lab.export_platform_homologation \
  --runs /caminho/rodada \
  --candidate /caminho/server-guardian.zip \
  --output docs/qualifications/catalog-1.2.0
PYTHONPATH=tools:sg-module00-controller-agent-v0.1 python3 tools/validate_homologation.py
```

O exportador verifica assinatura, declaração, plataforma, boots, remoção dos fixtures, resultados da aplicação e igualdade das fontes de execução. Primeiro monta os recibos em uma área temporária e executa os coletores e o validador existentes. Só depois grava os novos registros no repositório. Acrescenta aliases de brokers sem substituir chaves antigas. Não renomeia nem reassina recibos históricos.

A pasta pública contém somente relatórios, declarações observadas, proveniência e hashes. Confira seu conteúdo e `SHA256SUMS` antes do commit; a hash sozinha não autentica o autor. O CI valida o catálogo contra os recibos atuais antes de gerar o artefato.

## Concluir

Execute a regressão nas versões Python mantidas, confira a documentação gerada e teste o pacote final com instalação dos dois papéis, atualização, preservação do estado e rollback. Testes locais de código não substituem o ensaio de VM. Teste também os jobs de integração com PostgreSQL no GitHub.

Conserve diagnósticos quando uma etapa falhar. Depois de exportar e validar as evidências, desligue os convidados e remova somente discos, seeds, contas e chaves temporárias daquela rodada. Preserve as bases de referência, o Controller privado confiável, os relatórios e o histórico assinado. Um novo ensaio usa saídas novas.

Publicação de uma tag ou release assinada exige sua configuração própria de distribuição e chave confiável. Homologar estes cinco controles não libera senhas, firewall, DNS ou outros experimentos automaticamente e não comprova compatibilidade de aplicações de clientes.
