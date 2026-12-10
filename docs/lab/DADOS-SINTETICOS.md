# Empresas fictícias no Guardian Labs — dev.11

A dev.11 amplia a base inicial de quatro setores para 14 perfis e acrescenta o [assistente local com revisão e consentimento](ASSISTENTE-LOCAL.md). O exemplo inicial abaixo continua pequeno; use `companies/labs/examples/all-sectors.json` para os 14 setores.

O Labs cria dados sintéticos sem cadastro, serviço de IA pago, dados de produção ou novas VMs. O foco é preparar cenários pequenos para testar contratos e integridade antes de ensaiar alterações no sistema. Nenhuma geração aplica hardening.

## Primeiro uso: quatro setores

Na pasta do código, use um ambiente Python com as dependências opcionais do Labs:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r companies/labs/requirements.txt
.venv/bin/python -m companies.labs data suite companies/labs/examples/four-sectors.json --output "$HOME/guardian-labs/cenario-001"
.venv/bin/python -m companies.labs data check "$HOME/guardian-labs/cenario-001/banco-demo"
.venv/bin/python -m companies.labs data rehearse "$HOME/guardian-labs/cenario-001/banco-demo"
```

Reutilize o ambiente nas próximas execuções. Escolha uma pasta nova para cada geração; uma pasta existente não é sobrescrita. Todos os dados e bancos gerados ficam fora do código e do Git. A suíte aceita até 16 empresas distintas e 50 mil registros-base no total; cada empresa aceita de 2 a 10 mil registros-base. As tabelas relacionadas produzem registros adicionais. Esses limites não são uma medição de capacidade do computador.

| Perfil | Tabelas | Regra verificada |
|---|---|---|
| `banking` | Partes, contas, transferências e lançamentos | Dois lançamentos por transferência, saldos e conservação do dinheiro |
| `commerce` | Partes, produtos, pedidos e itens | Total do pedido e baixa de estoque |
| `industry` | Fornecedores, matérias-primas e lotes | Consumo por unidade e estoque restante |
| `public` | Fornecedores, dotações, empenhos e pagamentos | Valores pagos não excedem liquidação, empenho ou dotação |

O perfil público é um modelo didático simplificado. Não representa todos os procedimentos, regras contábeis, licitações ou requisitos legais de um órgão. Os demais perfis também não reproduzem um core bancário, ERP ou aplicação industrial completos.

Para criar uma empresa individual:

```bash
.venv/bin/python -m companies.labs data generate --company meu-banco --sector banking --records 100 --seed 42 --output "$HOME/guardian-labs/meu-banco-001"
```

Cada diretório contém `data.json`, CSVs, `dataset.sqlite3`, `openapi.json`, `validation.json` e `manifest.json`. O JSON é a representação canônica; SQLite impõe referências e é conferido por `foreign_key_check` e `integrity_check`. Nomes recebem marcador SIMULADO, e-mails usam `.test` e IDs têm prefixo da empresa. Não são gerados CPF, CNPJ, dados bancários reais ou notas fiscais.

A reprodução depende de seed, identificador da empresa, perfil, versão das regras e versão do Faker. Para bytes SQLite idênticos, conserve também sua versão SQLite. Não há garantia de reprodução entre versões arbitrárias das ferramentas. O manifesto é um índice de hashes local, sem assinatura; não substitui as evidências assinadas do produto.

`check` detecta inconsistência, adulteração acidental e referências quebradas. `rehearse` abre o banco, cria backup SQLite em uma pasta temporária, altera um valor na cópia, executa rollback, reabre e compara os dados. O original deve permanecer inalterado. Isso prova persistência/rollback SQLite local; não prova reboot, rollback de hardening ou restauração de aplicações de clientes.

## API simulada com Prism

Prism é opcional e executa como processo local separado. Instale Node compatível (>=18.20.1) e a versão fixada em uma pasta de ferramentas fora do projeto:

```bash
npm install --prefix "$HOME/guardian-labs-tools/prism" --no-audit --no-fund @stoplight/prism-cli@5.14.2
.venv/bin/python -m companies.labs data serve "$HOME/guardian-labs/cenario-001/banco-demo" --prism "$HOME/guardian-labs-tools/prism/node_modules/.bin/prism" --port 8788
```

Em outro terminal:

```bash
curl http://127.0.0.1:8788/companies/banco-demo/accounts
```

O servidor se vincula a `127.0.0.1`. Use Ctrl+C para encerrar. Somente exemplos GET são gerados, limitados aos primeiros 25 registros de cada tabela. Prism entrega respostas estáticas: não consulta o SQLite, não processa transferências e não possui autorização SaaS. Rotas desconhecidas ou métodos de escrita devem ser recusados. Separar os caminhos de empresas não equivale a autenticação/isolamento de um serviço público. Para outra empresa, execute sobre o diretório dela e use outra porta local.

## AMLSim real, isolado

A integração inicial executa o **gerador Python de grafos do IBM/AMLSim**, em revisão fixada. A parte Java de simulação de eventos é distinta e não foi homologada neste bloco.

O projeto upstream depende de NetworkX 1.11. Para não instalar dependências antigas no Guardian, use ambiente separado Python 3.12, versão exercitada aqui:

```bash
git clone https://github.com/IBM/AMLSim.git "$HOME/guardian-labs-tools/amlsim"
git -C "$HOME/guardian-labs-tools/amlsim" checkout 7338a4bcb1af9bcfea2201ad7daccfe2a4d569ca
python3.12 -m venv "$HOME/guardian-labs-tools/amlsim-env"
"$HOME/guardian-labs-tools/amlsim-env/bin/python" -m pip install numpy==1.26.4 networkx==1.11 decorator==5.2.1
.venv/bin/python -m companies.labs data amlsim --repository "$HOME/guardian-labs-tools/amlsim" --python "$HOME/guardian-labs-tools/amlsim-env/bin/python" --seed 42 --output "$HOME/guardian-labs/amlsim-001"
```

Debian 13 normalmente usa Python 3.13; o ambiente Python 3.12 acima precisa ser preparado separadamente para esse adaptador. Os perfis Faker e Prism não exigem essa versão antiga de dependências. A ferramenta não instala runtimes ou JARs automaticamente.

O adaptador recusa revisão divergente e alterações na árvore upstream, cria configuração própria e registra os resultados e logs. Um bridge `fractions.gcd` atua somente no processo externo, para compatibilidade do NetworkX antigo; não modifica o código upstream ou o processo do Guardian.

O cenário `guardian-small-normal-v1` tem 100 contas e dez modelos normais. Foi criado porque a amostra upstream de 100 contas declara uma distribuição de graus com tamanho 389, incompatível com esse total. Configuramos distribuição consistente, grau mínimo de candidatos e nenhuma tipologia de alerta, sem alterar a implementação upstream.

Na rodada observada, foram geradas 100 contas e dez arestas ativas; a repetição com o mesmo ambiente e seed produziu os mesmos CSVs. Arestas representam topologia, não transferências executadas. Esses arquivos não são automaticamente unidos às contas do dataset Faker; IDs e regras dos dois conjuntos são distintos. Não apresentar esse cenário como teste de prevenção a lavagem de dinheiro.

O script Java upstream usa parâmetros antigos de JVM e até 4 GB de heap. Compilação, JARs externos, parâmetros compatíveis e uma bateria pequena do motor Java ficam para etapa própria; não iniciar esse script automaticamente no computador de 4 GB. Nenhum simulador bancário Java ou teste antifraude foi certificado nesta entrega.

## Uso para hardening

O próximo ensaio pode executar consultas e operações de uma aplicação de referência, registrar baseline, aplicar um controle já autorizado e repetir as verificações, incluindo rollback. Os dados sintéticos tornam esse ensaio repetível. Para afirmar compatibilidade com um cliente, ainda é necessário adaptar contratos, versões e verificações à aplicação dele.

Não importar dumps de produção por padrão. Um perfil é dado declarativo, sem scripts, templates executáveis ou comandos do cliente. As APIs públicas são `companies.labs.synthetic_data` e `validate_synthetic_data`. Descubra o componente com `guardian-dev.py contexto labs-synthetic`.

## Dependências e Git

Faker usa licença MIT; Prism e AMLSim declaram Apache 2.0. As versões/origens estão em `companies/labs/tools.lock.json`; dependências transitivas possuem seus próprios termos. Nenhum código upstream, `node_modules`, JAR, dataset grande ou ambiente virtual foi incorporado ao repositório.

O CI cotidiano continua com um job. Ele instala apenas Faker para os testes Python; não instala Node, PostgreSQL ou Java para este bloco. Os testes reais de Prism e AMLSim são ensaios explícitos locais e seus limites devem acompanhar os relatórios. Não substituir teste externo por mock silencioso nem promover a qualificação antiga para o novo runtime.
