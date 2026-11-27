# SG03 — Kernel reconcile v0.2 (somente leitura)

## 1. Preparação no host Fish

Na raiz do projeto, inspecionar e extrair o incremento, sem sobrescrita silenciosa:

```fish
set ROOT /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
set ZIP ~/Downloads/sg03-kernel-reconcile-v0.2.zip
cd $ROOT; or exit 1
unzip -t $ZIP; or exit 1
unzip -l $ZIP
# O incremento contém a baseline v0.1 e arquivos novos. Sem sobrescrever.
unzip -n $ZIP 'modules/module_03/*' -d $ROOT; or exit 1
```

Se houver arquivos anteriores distintos, comparar antes de qualquer substituição.

## 2. Testes no host (sem sudo, não audita a VM)

```fish
.controller-venv/bin/python -m pytest -q modules/module_03/tests/test_kernel_baseline.py modules/module_03/tests/test_kernel_reconcile.py
.controller-venv/bin/python -m modules.module_03.kernel_baseline.reconcile
# Código 3 = conflito de política conhecido (esperado neste incremento).
```

## 3. Diagnóstico da falha de importação na VM

```fish
vagrant ssh -c 'pwd; ls -ld /vagrant /vagrant/modules /vagrant/modules/module_03 /vagrant/modules/module_03/kernel_baseline 2>&1; python3 -c "import os; print(os.path.realpath(\"/vagrant\"))"'
vagrant ssh -c 'cd /vagrant && python3 -c "import importlib.util; print(importlib.util.find_spec(\"modules.module_03.kernel_baseline\"))"'
```

Se o módulo não estiver visível, **não** ajustar PYTHONPATH arbitrariamente. Confirmar primeiro se o Vagrant compartilha a raiz do projeto em `/vagrant` e se a extração foi feita na raiz correta. Execução local no host não valida a VM.

Quando o pacote estiver visível na VM:

```fish
vagrant ssh -c 'cd /vagrant && python3 -m modules.module_03.kernel_baseline'
vagrant ssh -c 'cd /vagrant && python3 -m modules.module_03.kernel_baseline.reconcile'
```

O reconciliador retorna código 3 em conflito de política; não é falha de importação.

## Critérios de homologação

- Testes da baseline e reconciliação passam.
- Importação resolvida com confirmação explícita de caminho na VM.
- Relatório distingue baseline KRN-002=1 e catálogo SG-03-KPTR=2.
- Nenhuma aplicação, autorização, evidência assinada ou persistência é alegada.
- Sem chamada de broker. O contrato de escrita deve ser solicitado ao SG00.

## Recuperação

Nenhuma configuração de SO é alterada. Para reverter este incremento de código, remover **somente** os arquivos novos após verificar que não estavam presentes antes; arquivos existentes extraídos com `-n` não são sobrescritos.
