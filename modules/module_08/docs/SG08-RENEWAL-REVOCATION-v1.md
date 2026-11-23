# SG08 — Bloco 05: renovação e revogação assinadas

## Escopo

- Sem mudanças no Módulo 00 ou nos módulos de hardening.
- Verificador de documentos Ed25519 com domínios independentes `SERVER-GUARDIAN-RENEWAL-V1\x00` e `SERVER-GUARDIAN-REVOCATION-V1\x00`.
- Renovações têm `license_id`, `revision`, SHA-256 exato da licença anterior e da licença substituta, `issued_at` e `issuer_key_id`. O código confirma assinatura de ambas as licenças e do documento de renovação. Uma renovação não pode reduzir a expiração nem retroceder a emissão.
- Listas de revogação contêm sequência monotônica global, `issued_at`, `expires_at`, emissor e listas ordenadas e únicas de IDs de licenças, ativações e chaves emissoras.
- Sem dependência de rede, chaves privadas, CLI de emissão nem execução remota. A geração de documentos fica para um futuro emissor administrativo privado.
- Documentos têm limite de 64 KiB, JSON sem campos extras, números fracionários nem chaves duplicadas.

## API

```python
from modules.module_08.renewal import (
    verify_renewal, verify_revocations, import_renewal,
    import_revocations, read_revocation_snapshot,
)
from modules.module_08.revocation import check_revocation
```

`verify_renewal(renewal_document, previous_license, replacement_license, trusted_keys)` apenas autentica e valida os vínculos. `import_renewal(state_db_path, renewal_document, previous_license, replacement_license, trusted_keys)` persiste revisão e digest sem admitir retrocessos. O primeiro documento importado deve ter revisão 1; as revisões seguintes devem ser consecutivas e apontar para o último SHA-256 aceito.

`verify_revocations(document, trusted_keys)` verifica a assinatura. `import_revocations(state_db_path, document, trusted_keys)` mantém a sequência mais alta conhecida; para uma mesma sequência, aceita apenas documento com hash idêntico. `read_revocation_snapshot(path, trusted_keys)` lê a lista persistida e verifica novamente assinatura, sequência e hash.

`check_revocation(document_or_none, trusted_keys, *, license_id, activation_id, license_issuer_key_id, activation_issuer_key_id, now=None)` retorna `clear`, `revoked`, `unknown` ou `invalid_list`. Ausência de lista ou lista fora da janela de validade não gera resultado `clear`. Revogações conhecidas continuam sendo indicadas mesmo após o vencimento da lista.

## Limitações e integração futura

- **Este bloco não altera os verificadores dos Blocos 01–04 e não bloqueia operações.** O adaptador comercial do Bloco 06 deverá selecionar a licença renovada autorizada, consultar o registro local de revisão e usar somente a última lista confiável de revogação. Antes dessa integração, os verificadores antigos não consultam revogações automaticamente.
- O registro SQLite não é inviolável: restauração ou exclusão completa de estado local por um administrador pode reverter sequências. Não é possível garantir revogação imediata sem conectividade nem impedir substituição do código Python.
- A origem dos documentos assinados deve ser autenticada pelos procedimentos operacionais do fornecedor. As chaves privadas do emissor não fazem parte do pacote de cliente.
- O diretório pai do banco SQLite deve ser previamente criado, pertencer ao usuário do Controller e ser privado (`0700`); o banco recebe `0600` e não pode ser symlink nem hardlink. O processo não solicita root.
- O bloqueio comercial deverá acontecer **antes** de novas operações; rollback e recuperação continuarão disponíveis, independentemente do estado comercial.
- Para integração de rotação de chaves e revogações de chaves emissoras, a lista deve ser assinada por uma chave ainda confiável, separada da chave revogada.

## Política comercial pendente

Novos planos, descontos, preços e regras de atendimento não são definidos por este incremento. Transferência de instalações fica no fluxo administrativo de ativação/Bloco 06.
