# SG08-C03-P8 — Matriz de homologação real (pendente)

A execução do preflight no computador host com `ID=debian VERSION_ID=13` **não** homologa a VM Ubuntu Server. Para cada alvo, executar comandos dentro do sistema-alvo, com o venv correto. Não instalar ou atualizar software automaticamente.

## Alvos

| Alvo | Estado atual | Evidência necessária |
|---|---|---|
| Debian 13 (host) | Preflight passou, informado pelo proprietário | Testes completos nesse host e auditoria de pacote |
| Ubuntu 22.04 Server (VM) | Não confirmado | Preflight + suite SG08 + testes SG00 de recuperação em VM isolada |
| Ubuntu 24.04 Server (VM) | Não executado | Idem |
| Debian 12 Server (VM) | Não executado | Idem |
| Debian 13 Server (VM) | Não executado | Idem |

## Execução em cada VM

1. Confirmar que os comandos rodam dentro da VM: `cat /etc/os-release` e `python3 --version`.
2. Usar o venv Python do Controller e não presumir que o host tenha as dependências certas.
3. Executar: `.controller-venv/bin/python -m modules.module_08.distribution.platform_readiness`.
4. Executar: `.controller-venv/bin/python -m pytest -q modules/module_08/tests`.
5. Executar: `.controller-venv/bin/python -m modules.module_08.distribution.dependency_inventory`.
6. Executar: `.controller-venv/bin/python -m modules.module_08.distribution.environment_inventory`.
7. Verificar separadamente a assinatura do pacote antes de instalar, usando `release_preflight` e um digest de registro confiável recebido por canal independente.
8. O responsável do Módulo 00 executará os testes de integração operacional de hardening/recuperação no laboratório autorizado, registrando o status do gate e evidências de rollback.

As saídas são inventários e diagnósticos, não comprovação de funcionamento em produção. Guardar relatórios fora do repositório e sem chaves privadas, tokens, identificadores sensíveis ou informações pessoais.

## Critérios que impedem o SG08_RELEASE=PASS

- O ponto real de início de nova operação do Controller não chama o gate comercial de maneira autenticada e fail-closed.
- Não há evidência operacional de rollback/recuperação mesmo com licença ausente, expirada ou revogada.
- Uma distribuição suportada não foi testada em seu ambiente real.
- O pacote assinado não é validado antes da instalação.
- A revisão de licenças de dependências transitivas e componentes externos (incluindo Lynis), termos contratuais e requisitos fiscais está pendente.
- Não há procedimento de backup e restauração da chave privada comercial testado de forma segura.

## Observação sobre software de terceiros

Metadados `License-Expression` apontam declarações de licença, não aprovação jurídica. Conferir licença integral, avisos de copyright, obrigações de redistribuição e compatibilidade do modo de integração. O conjunto de pacotes do ambiente Python não substitui inventário de ferramentas do Linux nem do emissor privado.
