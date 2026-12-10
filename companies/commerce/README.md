# Licenças e operação comercial

Licenciamento existente e cobrança/documentos fiscais em simulação local.

Apresentação de licenças em sectors/license_presentation; autoridade SG08 preservada em modules/module_08. Billing e emissão simulada estão em sectors/billing e sectors/invoicing. Integrações bancária e municipal reais permanecem bloqueadas e não configuradas.

API pública:

```python
from companies.commerce import verify_license, billing
```

Contrato e dados: `company.json`. Regras locais: `AGENTS.md`.

```bash
python3 -m companies.commerce about
python3 guardian-holding.py test commerce --output DIRETORIO_NOVO
```

Consulte `docs/ARQUITETURA-4-EMPRESAS.md` para dependências, compatibilidade e limites. Recursos legados são propriedade desta empresa conforme inventário; a estrutura não autoriza ler bancos privados de outra empresa.

Experimente `python3 -m companies.commerce billing demo`. Veja [regras e limites](../../docs/saas/COBRANCA-E-REPLICAS.md). Nenhum dinheiro é movimentado e os documentos não têm validade fiscal.
