# Sistemas operacionais e SaaS

Hardening, Controller/Agent, SaaS, treinamento, interface e entrega.

SaaS e interfaces em sectors/saas e sectors/people; controles instalados e protocolo continuam nas cápsulas existentes para preservar os caminhos.

API pública:

```python
from companies.platform import accounts, training, controls
```

Contrato e dados: `company.json`. Regras locais: `AGENTS.md`.

```bash
python3 -m companies.platform about
python3 guardian-holding.py test platform --output DIRETORIO_NOVO
```

Consulte `docs/ARQUITETURA-4-EMPRESAS.md` para dependências, compatibilidade e limites. Recursos legados são propriedade desta empresa conforme inventário; a estrutura não autoriza ler bancos privados de outra empresa.

Perfis de segurança locais: `python3 guardian-standards.py wizard --output PASTA_NOVA`. Escolha, impacto e HTML/JSON sem aplicar alterações. Veja [referências, conflitos e guard do workflow](../../docs/security/PERFIS-E-CONFLITOS.md). Referências externas permanecem sem implementação validada; não há certificação.

O [assistente de primeiro uso no Debian](sectors/interface/primeiro_teste.py) delega as operações ao broker existente. O [contrato de leitura de sysctl](sectors/control_plane/contracts/sysctl-read-v1.md) documenta a interface assinada da cápsula Controller/Agent.

No assistente de uma máquina, a opção **3 — Identificar portas e alertas USB**
lê o sysfs sem sudo. Mostra a rota Linux, a informação disponível sobre o
dispositivo agora conectado, a corrente declarada e o contador de sobrecorrente
quando o kernel o expõe. Para acompanhar novas ocorrências no terminal use
`python3 -m companies.platform.sectors.interface.usb_status --vigiar`.
