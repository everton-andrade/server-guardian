# SG08 — Bloco 04, contrato de registro de vagas v1

## Fronteira

Esta camada é um ledger local de **servidores licenciados**, não um inventário, verificador de identidade do SG00, nem um autorização de operação. Não usa SSH nem altera servidores. Recebe um identificador estável, previamente validado pelo Controller, e valida a assinatura da licença e ativação offline antes da admissão.

## Estados

- `registered`: servidor adicionado em transação exclusiva.
- `already_registered`: operação idempotente, nenhuma vaga extra consumida.
- `removed`: vaga liberada, evento histórico preservado.
- `already_removed`: idempotente, sem evento novo.
- `invalid_activation`: licença, identidade ou certificado local não autentica.
- `policy_rejected`: contrato comercial não permite registro; `policy_status` explica (`expired`, `server_limit_exceeded`, etc.).
- `invalid_request`: ID, operação ou relógio inválidos.
- `storage_error`: armazenamento inseguro, corrompido ou incompatível.

`operation_permitted` é sempre `False`, inclusive para registros aceitos.

## Banco de dados

SQLite padrão, modelo `metadata` (versão do esquema, licença e identidade de instalação), `seats` (ID e estado ativo) e `events` (sequência, ID, register/remove). Nenhuma remoção física automática. O arquivo deve estar em diretório já existente e privado. Operações de admissão serializadas por `BEGIN IMMEDIATE`; o limite é checado na mesma transação da inserção. Não usar dois bancos diferentes para um mesmo escopo de licença e instalação.

A trilha de eventos é operacional, não uma evidência imutável. Cópia de banco, restauração de snapshot de VM, adulteração por administrador e uso simultâneo em Controllers distintos não são bloqueados criptograficamente em modo offline. Essas limitações serão tratadas futuramente por distribuição/ativação e termos comerciais; não ocultar a limitação do cliente.

## Política de remoção

Uma vaga pode ser removida mesmo se a licença venceu. A operação não apaga evidências, não desfaz hardening e não executa processos. O adaptador controlador deverá autenticar o usuário e aplicar permissões administrativas. A troca de máquina não transfere automaticamente o banco ou a ativação.

## Testes

Concorrência para última vaga; idempotência; limites; expiração; ativação inválida; vínculo de instalação; IDs inválidos; feature ausente; symlink e hardlink; permissões perigosas; SQLite corrompido; histórico preservado; ausência de subprocessos. Total esperado do Módulo 08: 81 testes, incluindo os 63 blocos anteriores.
