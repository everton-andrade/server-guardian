# Bloco 1 — CLI de organizações, usuários e permissões

Versão: 0.4.0-dev.2. Implementação e validação local do CLI concluídas no escopo descrito. Não foi criada GUI nem implantado serviço SaaS de rede.

- 36 testes novos do domínio SaaS incluídos na regressão final.
- Bateria incremental de integração com a autenticação existente: 38 testes aprovados; depois, a bateria final de isolamento com o caso adicional de cursor: 12 aprovados.
- Regressão completa ao término do bloco: **1.773 aprovados e 3 ignorados**.
- Aceitação funcional: **12 verificações e 37 execuções de processos CLI**, com Python 3.13.5 em userland Debian 13.

Foram verificados inicialização única, privacidade dos arquivos, persistência em processos separados, isolamento entre organizações, impossibilidade de elevar privilégios, preservação do último administrador, revogação de sessões por alteração/suspensão, limitação de login, auditoria, recuperação local e restauração consistente de snapshot SQLite. As contas e senhas foram sintéticas e os bancos temporários removidos.

A aceitação funcional registrou o hash do runtime em resultado.json. Os logs de regressão são preservados ao lado deste documento. As verificações de expiração e concorrência também constam nos testes automatizados; não houve espera de 30 minutos nem teste de reboot físico.

## Limites

A evidência é do CLI neste ambiente Debian 13 (container/userland), sem novas VMs, hardware físico ou implantação no computador do proprietário. Não homologa uma API externa, MFA, recuperação por e-mail, cobrança, máquinas, execução remota, GUI ou todo o sistema de hardening. O banco local é acessível à conta do sistema proprietária, considerada autoridade administrativa; não foi oferecido shell a clientes.

O CLI não substitui a autenticação do painel existente e não altera o broker ou os contratos Ed25519. A autenticação antiga foi incluída na bateria de regressão. Qualificações anteriores de hardening 0.4.0-dev.1 permanecem vinculadas à sua fonte, sem serem transferidas para 0.4.0-dev.2.

## Uso e próximos passos

Consulte [o guia do CLI](../../saas/CLI.md). A verificação no computador do proprietário e os requisitos para piloto externo, incluindo MFA, continuam pendentes. A GUI permanece sem implementação; não iniciar a adaptação visual antes de aprovar o escopo de homologação CLI correspondente.
