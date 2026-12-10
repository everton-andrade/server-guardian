# Diagnóstico de atualizações e portas — 0.4.0-dev.5

Implementados os dois blocos recomendados: diagnóstico de atualizações automáticas e política de listeners conforme o papel da máquina. A execução é somente leitura no sistema auditado. A política salva no Controller é uma referência, sem ativação de atualizações, fechamento de portas, mudanças SSH ou concessão de privilégios.

## Validação

- **1.853 testes aprovados, 0 falhas, 3 skips**, em 32,298 s no executor (Python 3.12).
- **33 testes novos**, incluídos na regressão: parsing, padrões APT, ausência de configuração, intervalos zero, dados inacessíveis, falhas, IPv4/IPv6, cgroups, associação parcial, política por papel, escopo de cliente, privilégios administrativos, histórico/revisões e orçamento do envelope assinado.
- Contas: **12 verificações em 37 comandos reais**, Python 3.13.5 no Debian 13 userland.
- Operações: **10 verificações em 26 comandos CLI**, incluindo política persistida e negação de acesso de outro cliente. Dois Agents locais em processos separados com verificadores criptográficos existentes; transporte SSH substituído pela ponte local de subprocessos, conforme o laboratório já existente.
- Comando local executado no Python padrão do Debian 13, sem cadastro SaaS e sem sudo, gerou HTML e JSON privados.

As aceitações de contas e operações têm a mesma identidade de runtime final. Os skips são os dois módulos da API de laboratório sem psycopg/fastapi e uma leitura de procfs sem a propriedade root exigida. Dois skips de coleção podem representar vários testes não executados. Não são aprovação de API ou sistema físico.

## Implementação

| Área | Resultado |
|---|---|
| Atualizações | Configuração efetiva APT filtrada, pacote unattended-upgrades, timer, última tentativa observada do serviço APT e upgrade-stamp. Sem retenção de proxy, mensagens brutas ou credenciais. |
| Manutenção | Janela com fuso IANA, dias e horários validada e registrada por administrador. O campo window_enforcement permanece not_verified; a declaração não restringe o timer. |
| Portas | Listener, endereço IPv4/IPv6, interface e processo/unidade cgroup quando visíveis. Falta de processo/serviço é parcial, sem elevar privilégio. |
| Papel | Controller, Agent e estação com lista explícita de portas/endereço/serviço. Papel não autoriza nenhuma porta por padrão. |
| Isolamento | Só administrador do cliente/plataforma pode atualizar a política; leitores/operadores não podem. Histórico e revisão persistem sem apagar contas ou operações anteriores. |
| Experiência | guardian-diagnostics.py permite primeiro diagnóstico sem conta. O painel SaaS e relatório mensal incorporam dados legíveis e JSON. |
| Integridade | Novos campos entram no inventário assinado existente. Para respeitar o envelope, listas legadas podem ser compactadas mantendo hashes/contagens; truncamento novo fica parcial. Não houve reimplementação de criptografia, broker, replay ou rollback. |

## Observação real deste ambiente

O diagnóstico encontrou unattended-upgrades não instalado e não confirmou timer/última tentativa via systemd. Ausência da flag de reboot foi mantida desconhecida. Sem política, os listeners não foram declarados conformes. Esses são resultados reais do ambiente, sem simular serviços disponíveis; não equivalem à homologação de um Debian iniciado com systemd.

Endereços/PIDs da máquina de execução não foram copiados para este relatório público. O resultado local completo está no diretório de execução privado. O exemplo visual no projeto usa dados inventados, identificados como demonstração.

## Usar

Na pasta do projeto:

```bash
python3 guardian-diagnostics.py --output /tmp/guardian-diagnostico-001
```

Abra relatorio.html no caminho informado; a pasta precisa ser nova. Veja [o guia](../../saas/DIAGNOSTICO.md) para política local, cadastro SaaS, janela de manutenção e interpretação de cobertura.

## Próximos limites

Ainda falta homologar timer e associação de serviços em Debian 13 CLI iniciado com systemd e com o nível de acesso real do Agent. Não houve reboot, broker root ou varredura externa nesta rodada. SSH/privilégios e integridade do quadro de recomendações anterior não foram reimplementados. Depois da homologação CLI, adaptar/verificar Debian GUI.
