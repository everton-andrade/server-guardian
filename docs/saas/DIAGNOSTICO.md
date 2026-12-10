# Atualizações automáticas e portas: diagnóstico antes de alterar

Na versão 0.4.0-dev.5, o Debian 13 CLI recebe dois diagnósticos. Eles não ativam unattended-upgrades, não atualizam listas APT, não instalam pacotes, não fecham portas nem reiniciam a máquina.

## Primeiro teste, sem conta SaaS

Dentro da pasta extraída ou clonada:

```bash
python3 guardian-diagnostics.py --output /tmp/guardian-diagnostico-001
```

Não use sudo. Abra o caminho `relatorio.html` indicado no terminal. O mesmo diretório contém `relatorio.json`. Escolha uma pasta nova em cada execução. Código de saída zero significa que o relatório foi gerado, não que a máquina está conforme. Este caminho local utiliza a biblioteca padrão do Python 3.10+ e não exige cadastro, Vagrant ou VM.

Para automação, use `--json`. Para comparar com sua política local, acrescente `--policy /caminho/politica.json`. Uma política passada ao diagnóstico local não modifica políticas SaaS ou configurações do sistema.

## O que se observa sobre atualizações

- Instalação do pacote unattended-upgrades, separada de sua configuração.
- Configuração efetiva obtida por `apt-config dump`: habilitação de APT periódico, intervalos, origens permitidas e configuração de reinício automático. A saída exporta somente chaves permitidas; configuração de proxy e mensagens brutas não são incluídas.
- Estado, habilitação após boot, próximo disparo e último disparo do timer `apt-daily-upgrade.timer`.
- Início/fim, Result e ExecMainStatus de `apt-daily-upgrade.service`. Esse é o serviço APT periódico: execução bem-sucedida pode ser um no-op. Não comprova que o comando unattended-upgrade instalou pacotes.
- Horário do `/var/lib/apt/periodic/upgrade-stamp`, quando acessível. É um indício separado de execução periódica, não comprovação independente de mudanças em pacotes.
- Atualizações disponíveis e de origem security no catálogo local, com sua idade, pelo observador já existente.
- Flag de reinício existente. Ausência de `/var/run/reboot-required` no Debian continua desconhecida, não "reinício dispensado".

Quando `apt-config dump` é legível e uma opção não está declarada, o relatório indica os padrões usados pelo APT/unattended-upgrades. Configuração não interpretável fica inconclusiva. Esta versão não interpreta agendadores customizados, cron arbitrário ou políticas corporativas externas.

Se systemd estiver indisponível, houver timeout ou faltar permissão, o campo aparece desconhecido/parcial. Não instale nem ative um serviço apenas para deixar o relatório verde. Atualizações manuais podem ser uma decisão válida: confira a política operacional da máquina.

## Papel e portas esperadas no SaaS

No Controller, autenticado como administrador da organização, crie um arquivo de referência:

```json
{
  "schema": "sg.machine-diagnostic-policy.v1",
  "role": "controller",
  "listeners": [
    {
      "protocol": "tcp",
      "port": 22,
      "addresses": ["127.0.0.0/8", "::1/128"],
      "service": "ssh.service"
    }
  ],
  "maintenance_window": {
    "timezone": "America/Sao_Paulo",
    "days": [6],
    "start": "02:00",
    "end": "04:00"
  }
}
```

**É apenas um exemplo.** A regra acima só espera SSH em loopback; não descreve automaticamente o SSH da sua máquina. Substitua por endereços, portas e serviços que você verificou. Declarar um CIDR descreve o endereço local de escuta, não uma regra de origem do firewall. `*` autoriza qualquer endereço de escuta explicitamente; não use para esconder alertas.

Papéis válidos: `controller`, `agent` e `workstation`. Nenhuma porta é autorizada automaticamente pelo papel. `listeners: []` significa que nenhum listener é esperado; ausência de política significa que a avaliação ainda não foi definida. Uma regra pode omitir `service` para avaliar apenas porta/endereço e pode acrescentar `interface` para exigir a interface exata. Sem dados suficientes, essa exigência fica inconclusiva.

Use os IDs reais, não os nomes de exibição:

```bash
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" machine-policy --organization ID_ORG --machine ID_MAQUINA --file /caminho/politica.json
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" machine-policy --organization ID_ORG --machine ID_MAQUINA
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" machine-collect --organization ID_ORG
python3 guardian-saas.py --state "$HOME/.local/state/server-guardian-saas" dashboard --organization ID_ORG --export-dir /tmp/guardian-painel-001
```

A conta precisa estar autenticada conforme [CLI.md](CLI.md). Só administradores podem modificar a referência; operadores e leitores não podem aprovar políticas. Cada alteração registra revisão, autor, horário e evento administrativo. O isolamento segue a organização da sessão, e não o ID fornecido por um cliente.

A política é uma lista de permissões para diagnóstico, não uma verificação de disponibilidade. Uma porta esperada que não esteja aberta não é marcada como serviço saudável ou defeituoso por esta avaliação: configure checks de saúde para isso. Ela não concede permissões ao broker nem aplica hardening.

## Janela de manutenção

`maintenance_window` pode ser `null`, quando ainda não foi acordada. Os dias são segunda=0 até domingo=6, e o fuso deve ser IANA. Janelas que atravessam meia-noite são aceitas; os dias se referem ao início da janela.

A janela é uma **declaração operacional**, não configuração de systemd/APT. O relatório mantém `window_enforcement=not_verified`: cadastrar uma janela não prova que atualizações ou reboot automáticos ocorrerão nela. Uma implementação futura de ativação deverá conferir timezone, randomização do timer, reinícios, acesso alternativo e aprovação específica. Este bloco não executa essa ativação.

## Correlação porta → processo → serviço

O Agent usa `ss -H -lntup`, coleta endereços/interfaces com `ip -j address show` e associa PIDs visíveis a unidades .service por cgroups. Não solicita sudo nem deduz unidade pelo nome do processo.

PIDs ocultos, processos que terminem durante a leitura, namespaces e unidades sem cgroup identificável podem deixar a associação parcial. Uma regra que exige um serviço não é satisfeita por associação parcial. IPv4, IPv6, loopback, wildcard e endereço específico são diferenciados. Um endereço escutando em todas as interfaces pode estar fora de uma regra que só permite loopback.

Há limites de tempo, tamanho e quantidade de registros: até 64 listeners apresentados e orçamento aproximado de 10 KB por seção. Truncamento aparece como cobertura parcial, nunca conformidade. O inventário legado conserva hashes e contagens quando as listas precisam ser compactadas para manter o limite da resposta assinada. Evidências, assinaturas e proteção contra replay não foram removidas.

**Uma porta local em escuta não comprova que seja acessível pela Internet.** O diagnóstico não faz varredura externa e não valida firewall, NAT, roteamento ou regras do provedor. O processo visível também não comprova que o serviço funciona corretamente.

## Atualizar Agents e conservar evidências

Os campos novos entram no inventário assinado já existente, quando a coleta de frota é solicitada. Atualize o código dos Agents pelo procedimento existente sem regenerar suas identidades. Agents antigos continuam aceitos, com os diagnósticos ampliados desconhecidos.

As tabelas de política são uma extensão aditiva do SQLite existente. Contas, sessões, identidades e operações anteriores não são apagadas. Preserve backups e workspaces antes de uma atualização. A base antiga de comparação permanece válida para os campos originais; os novos diagnósticos não autorizam mudanças nem geram rollback de sistema, porque não alteram configurações.

## Limites da validação

Os testes locais cobrem parsing, IPv6, associação com cgroups em fixtures, dados ausentes, regras por papel, isolamento, permissões, revisões e orçamento da resposta assinada. O diagnóstico do ambiente real desta conversa pode mostrar systemd indisponível. Isso não é homologação do timer em um Debian iniciado com systemd, nem teste de reboot ou restauração física. SSH, privilégios e integridade do quadro de recomendações anterior não foram reimplementados neste bloco.

A versão 0.4.0-dev.6 acrescenta [SSH, privilégios, arquivos críticos, logs e teste isolado de restauração do Controller](ACESSO-INTEGRIDADE.md), com limites próprios.
