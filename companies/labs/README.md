# Bancadas e VMs

Preparação de ambiente, ensaios e contrato mínimo de réplica.

Ensaios em sectors/acceptance; toolkit lab/ mantido byte a byte porque seus scripts também são copiados isoladamente aos convidados. O preparador em sectors/replicas gera overlay e seed cloud-init de uma base limpa aprovada, sem iniciar VM. O resultado é representativo; boot e aplicações ainda precisam ser testados.

API pública:

```python
from companies.labs import laboratory, replica_plan, prepare_replica
```

Contrato e dados: `company.json`. Regras locais: `AGENTS.md`.

```bash
python3 -m companies.labs about
python3 guardian-holding.py test labs --output DIRETORIO_NOVO
```

Consulte `docs/ARQUITETURA-4-EMPRESAS.md` para dependências, compatibilidade e limites. Recursos legados são propriedade desta empresa conforme inventário; a estrutura não autoriza ler bancos privados de outra empresa.

Veja [réplicas e limites](../../docs/saas/COBRANCA-E-REPLICAS.md). Use `python3 -m companies.labs replica --help`.

## Dados sintéticos

Faker e regras de bancário, comércio, indústria e administração pública exportam JSON/CSV/SQLite fora do Git. Prism serve exemplos estáticos locais; AMLSim gera topologia em processo externo com dependências isoladas. Consulte [o guia](../../docs/lab/DADOS-SINTETICOS.md) para instalação, comandos e limites.

```bash
python3 -m companies.labs data --help
```

## Assistente local

14 perfis didáticos. Coleta explícita de metadados SQLite, modelos OpenAPI simples ou settings permitidos, revisão HTML, aprovação vinculada ao perfil e geração local. Exportação reduzida exige confirmação separada; não há transporte de rede ou gravação em banco remoto.

```bash
python3 -m companies.labs scenario wizard --output "$HOME/guardian-labs/cenario-001"
```

Veja [o guia do assistente](../../docs/lab/ASSISTENTE-LOCAL.md) para fontes, consentimento e limitações da amostra estrutural.

## Estabilidade de hardware

O [laboratório de hardware](sectors/validation/hardware/README.md) mede falhas
e recuperação de periféricos virtuais em Debian CLI. Cada ensaio preserva uma
placa de rede separada para gestão e gera um relatório HTML e um JSON técnico.
