# Base única para quatro perfis

A etapa 1 fixa uma base comum de código: **sg-base-20261201-01**. Ela identifica um pacote de validação; não altera a versão do catálogo nem representa uma release publicada.

O código selecionado é o pacote mais recente, validado no Debian CLI. O arquivo de origem foi preservado byte a byte, inclusive seu manifesto interno. Ele contém os comandos de terminal, a interface web, Controller, Agent e os executores existentes. Os quatro perfis usarão esse mesmo código, com configurações e evidências próprias.

SHA256 do arquivo `server-guardian.zip`:

```text
2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d
```

O [manifesto da base](../release/base-unificada.json) registra contratos, prioridades e situação de validação.

## Fila ativa

| Ordem | Perfil | Validação nativa deste pacote exato |
| --- | --- | --- |
| 1 | Debian 13 com GNOME | Concluída no escopo Debian cloud + GNOME emulado: três modos, persistência e rollback, 15 reboots de hardening e um de desativação. Perfil isolado do navegador; estabilidade multitab não homologada. |
| 2 | Debian 13 CLI | Concluída em imagem genericcloud limpa, sem ambiente gráfico; CLI instalada, três modos, 19 reboots e rollback. [Evidências e limites](qualifications/debian13-cli-20261202/README.md). |
| 3 | Ubuntu Server 24.04 LTS | Pendente para o pacote atual. Os cinco controles possuem evidências anteriores. |
| 4 | Ubuntu Desktop 24.04 LTS | Pendente. Existe preparação do ambiente, sem fechamento do ciclo completo atual. |

Implementação compartilhada não equivale a homologação nativa em todos os perfis. Os testes Python 3.10, 3.12 e 3.13 do pacote selecionado tiveram 1.708 aprovados e três ignorados em cada versão. O ensaio CLI anterior de 30/11 permanece no histórico. A rodada limpa de 02/12 concluiu 19 reboots, 273 checks HTTP/PostgreSQL, 32 checks CLI, 123 recibos do broker e 166 respostas Agent verificadas. A instalação por ISO e a frota com VMs distintas permanecem fora deste ensaio.

As evidências históricas continuam ligadas aos seus artefatos originais. Rocky, Mint, Windows e versões anteriores não fazem parte desta fila ativa. Seus arquivos não foram apagados e a compatibilidade já existente não foi removida do código.

## Distribuição neutra

A entrega `server-guardian-base-unificada.zip` contém:

- `server-guardian.zip`: código congelado, com o mesmo SHA256 da qualificação Debian CLI.
- `BASE-UNIFICADA.json`: os quatro perfis e a situação real de cada um.
- `LEIA-ME-PRIMEIRO.md`: ordem de leitura e limites da entrega.
- `verificar-base.py` e `SHA256SUMS`: verificação do pacote e de seu manifesto interno.
- Evidências e instruções anteriores do Debian CLI, identificadas como tal.

Após extrair a entrega, execute:

```bash
sha256sum -c SHA256SUMS
python3 verificar-base.py
unzip server-guardian.zip
cd server-guardian
```

A primeira verificação não precisa de dependências do produto. Os hashes verificam integridade, não autenticam por si só o distribuidor. Para verificar também as assinaturas das evidências CLI, use um Python com as dependências do projeto:

```bash
python3 verificar-evidencias-cli.py evidencias-cli --project-root server-guardian
```

Esse último comando é executado na pasta da entrega, após extrair o código. Ele não repete os testes da VM.

O README e os relatórios dentro do código congelado refletem a situação na data da qualificação anterior. Para a **prioridade atual dos quatro perfis**, consulte primeiro `LEIA-ME-PRIMEIRO.md` e `BASE-UNIFICADA.json`. Atualizar esses documentos de planejamento não modifica retroativamente o código ou os resultados já qualificados.

## Regras para as próximas etapas

Use o mesmo pacote congelado nas validações seguintes. Se for necessária uma correção funcional, gere uma nova identificação de base, novo manifesto e registre quais testes foram refeitos ou continuam válidos por comparação de fontes. Não substitua o ZIP sob o mesmo identificador por bytes diferentes.

Identidades, credenciais, dados e estado permanecem fora das releases e não integram esta distribuição. Cada VM deve ser cadastrada com suas identidades próprias. Os perfis são alvos de configuração e teste, não quatro forks do programa.

A etapa 1 não ativa mudanças de hardening, não converte os experimentos OpenSCAP em controles liberados e não transfere a nota Lynis de uma VM para outra. O clone experimental Ubuntu com registro Lynis 87 permanece uma referência separada.

## Etapas seguintes

2. Atualizar e validar o Debian gráfico com a base comum.
3. Concluída a rodada Debian CLI genericcloud limpa; instalação pela ISO permanece fora do escopo.
4. Atualizar e validar Ubuntu Server com os recursos atuais.
5. Concluir o ciclo completo no Ubuntu Desktop.
6. Fechar a matriz comum de instalação, atualização, auditoria, alertas, modos de hardening, verificações de aplicação, persistência e rollback.

Nenhuma VM nova foi criada nesta etapa e nenhum envio ao GitHub foi realizado.

## Fechamento da etapa 2 — 02/12/2026

Ver [resultado detalhado](RESULTADOS-BASE-UNIFICADA-ETAPA2.md). A mesma base congelada passou pelos três modos no Debian 13 com GNOME, incluindo persistência, rollback e atualização/reversão controlada do Controller. Ubuntu e uma instalação Debian CLI mínima nova permanecem pendentes. A imagem privada da bancada foi preservada em armazenamento persistente. Nada foi publicado no GitHub.
