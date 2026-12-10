# Auditoria e evidências

Diagnóstico, análise, critérios e verificação de resultados.

Implementações em sectors/diagnostics, sectors/evidence e sectors/assurance. Verificação delega ao SDK original; não há nova operação apply na API.

API pública:

```python
from companies.audit import verify_control_receipt, local_inventory
```

Contrato e dados: `company.json`. Regras locais: `AGENTS.md`.

```bash
python3 -m companies.audit about
python3 guardian-holding.py test audit --output DIRETORIO_NOVO
```

Consulte `docs/ARQUITETURA-4-EMPRESAS.md` para dependências, compatibilidade e limites. Recursos legados são propriedade desta empresa conforme inventário; a estrutura não autoriza ler bancos privados de outra empresa.
