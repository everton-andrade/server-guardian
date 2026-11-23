# SG08-C03-P5 — Compatibilidade preliminar

Comando read-only para executar nos quatro alvos: Ubuntu Server 22.04 e 24.04, Debian 12 e 13.

```fish
set ROOT /home/everton/security-test/lab-v03/sg-lab-automated-v0.3
cd $ROOT
set -lx PYTHONPATH $ROOT
.controller-venv/bin/python -m modules.module_08.distribution.platform_readiness
```

Retorno 0 significa somente versão da distribuição, Python e dependências compatíveis. **Não significa** homologação integral ou segurança do sistema. Não instala, atualiza ou altera configurações.

## Matriz de validação pendente

- [ ] Ubuntu Server 22.04 — execução em VM e testes completos.
- [ ] Ubuntu Server 24.04 — execução em VM e testes completos.
- [ ] Debian 12 — execução em VM e testes completos.
- [ ] Debian 13 — execução em VM e testes completos.

Em cada VM: registrar versão de SO, kernel, Python, dependências, retorno do preflight, bateria de testes, evidências, SHA-256 do artefato. Não reutilizar chave privada comercial.

## Bloqueios de lançamento

1. Aprovação do Módulo 00 para integração comercial no ponto de entrada real.
2. Homologação de recuperação real após falha em VM.
3. Matriz dos quatro sistemas com evidências.
4. Auditoria de dependências e contratos jurídicos/fiscais.
5. Releases assinados e instalação segura, não `unzip -n` como atualização.
