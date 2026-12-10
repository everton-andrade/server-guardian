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
