# SG08 — Bloco 03: Ativação offline v1

## Escopo

Identidade local persistente, solicitação de ativação sem segredos, autenticação
Ed25519 do certificado emitido externamente e armazenamento idempotente. **Não**
habilita automaticamente operações comerciais e **não** modifica o Módulo 00.

## Contratos

- `get_or_create_installation_id(identity_path) -> str`: gera `sg08-` + 32
  caracteres hexadecimais aleatórios usando UUIDv4, sem reutilizar chaves
  operacionais. O diretório-pai precisa existir e ser controlado pelo usuário.
- `create_activation_request(license_document, trusted_keys, identity_path)
  -> bytes`: verifica a licença e devolve JSON com `schema_version`,
  `license_id` e `installation_id`. O pedido pode ser enviado ao fornecedor;
  **não** contém segredo ou prova de posse da máquina.
- `verify_activation(license_document, activation_document, trusted_keys,
  installation_id) -> ActivationResult`: compara os vínculos e verifica a
  assinatura do emissor, sem gravar arquivos.
- `import_activation(..., identity_path, activation_path) -> ActivationResult`:
  verifica antes de persistir o certificado. Importações idênticas são
  idempotentes. Certificados diferentes exigirão política de substituição
  no Bloco 05 — não são sobrescritos neste bloco.
- `check_stored_activation(...) -> ActivationResult`: lê de volta e verifica
  novamente os artefatos. Nunca autoriza operação do Linux.

## Certificado de ativação

Envelope JSON estrito, máximo 8192 bytes:

```json
{
  "schema_version": 1,
  "payload": {
    "schema_version": 1,
    "license_id": "activation-test-license",
    "installation_id": "sg08-0123456789abcdef0123456789abcdef",
    "activation_id": "act-0123456789abcdef0123456789abcdef",
    "issued_at": "2026-11-16T00:00:00Z",
    "issuer_key_id": "commercial-key-2026"
  },
  "signature": "<base64url de 64 bytes Ed25519, sem padding>"
}
```

Os bytes assinados são:

`b"SERVER-GUARDIAN-ACTIVATION-V1\x00" + canonical_json({"schema_version": 1, "payload": ...})`

O `payload` acima é ilustrativo; a assinatura não é uma assinatura real.
Exigem-se JSON UTF-8 estrito, campos conhecidos, sem propriedades duplicadas,
sem floats, e com validações estritas de identificadores e datas UTC.

A chave privada do emissor nunca integra os artefatos do cliente. O processo de
emissão é administrativo e externo; os testes geram chaves efêmeras em memória.

## Segurança e limites

- Armazenamento atômico via arquivo temporário + hard link sem sobrescrita.
  Arquivos persistidos são modo `0600` e fsync; rejeitam symlink na última
  componente, hardlinks, donos diferentes e permissões ampliadas.
- Diretórios-pai e privilégios locais precisam ser geridos pelo instalador;
  este bloco não protege contra usuário root hostil nem caminhos ancestrais
  redirecionados. Usar diretório-pai privado e já existente.
- Offline não impede clonagem integral da identidade e certificados, nem
  revoga instantaneamente licenças. Registro e limites: Blocos 04 e 05.
- `activated=True` comprova **somente** assinatura e vínculo criptográfico.
  Não avalia expiração/entitlement (Bloco 02) e **não autoriza hardening**.
- O emissor deve autenticar contratualmente o comprador antes de assinar um
  pedido; o pedido público por si só não comprova identidade do cliente.
- Nenhum serviço, SSH, Agent, arquivo dos módulos 00–07 ou privilégio
  administrativo é acessado pelo Módulo 08.

## Homologação

`python -m pytest -q modules/module_08/tests` deve aprovar todos os testes;
63 previstos com os blocos 01–03. Homologação no ambiente do usuário ainda
é necessária para declarar `SG08_ACTIVATION=PASS`.
