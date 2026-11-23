# SG08 Bloco 07 — Distribuição comercial v1

## O que o incremento entrega

- Carregamento estrito de registro de chaves **públicas** Ed25519.
- Obrigatoriedade de SHA-256 de referência (`--keys-sha256`) para o registro: o valor **deve** ser obtido por um canal autenticado independente do arquivo.
- CLI local para `verify`, `request`, `import`, `activation-status`.
- Nenhum emissor, chave privada, API online, hardening ou integração de execução.
- Nenhuma alteração aos módulos 00–07.

**Este bloco é preparação de distribuição, não um sistema de emissão comercial pronto.** O emissor administrativo separado, a aprovação dos termos comerciais, a organização empresarial e a homologação de release ainda são necessários antes de vender.

## Formato do registro de chaves (exemplo ilustrativo)

```json
{"schema_version":1,"keys":{"commercial-key-2026":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}}
```

A chave acima não é uma chave pública comercial real. O valor é base64url sem padding dos 32 bytes da chave pública. Máximo de 32 chaves e 16 KiB; campos extras, duplicados e formatos ambíguos são rejeitados. Sem assinatura independente, o hash fixado é um mecanismo de distribuição por canal confiável, **não** uma PKI. Atualizações de chaves exigem nova aprovação do hash. Nunca aceitar um hash enviado no mesmo canal não autenticado que o arquivo.

## Fluxo operacional (Fish, na raiz da v0.3)

Criar um diretório de estado do Controller **fora do Git**, de acesso exclusivo ao usuário do Controller:

```fish
umask 077
mkdir -p ~/.local/share/server-guardian/licensing
chmod 700 ~/.local/share/server-guardian/licensing
```

O fornecedor fornece, por canal autenticado, `trusted-keys.json`, o respectivo SHA-256 de referência e uma licença assinada. O operador copia o registro e a licença para locais controlados por ele e ajusta:

```fish
set KEYFILE /caminho/seguro/trusted-keys.json
set KEYPIN SHA256_CONFIRMADO_POR_CANAL_INDEPENDENTE
set LICENSE /caminho/seguro/license.json
set STATE ~/.local/share/server-guardian/licensing
set CLI modules.module_08.distribution.cli

python3 -m $CLI --trusted-keys $KEYFILE --keys-sha256 $KEYPIN verify --license $LICENSE
python3 -m $CLI --trusted-keys $KEYFILE --keys-sha256 $KEYPIN request --license $LICENSE --identity $STATE/identity.json --output $STATE/request.json
```

O cliente entrega `request.json` ao fornecedor, que valida a identidade do cliente e **assina o certificado fora do repositório entregue**. Depois de receber o certificado de ativação:

```fish
python3 -m $CLI --trusted-keys $KEYFILE --keys-sha256 $KEYPIN import --license $LICENSE --identity $STATE/identity.json --certificate /caminho/certificado-recebido.json --activation $STATE/activation.json
python3 -m $CLI --trusted-keys $KEYFILE --keys-sha256 $KEYPIN activation-status --license $LICENSE --identity $STATE/identity.json --activation $STATE/activation.json
```

Para usar o virtualenv instalado, substitua `python3` por `.controller-venv/bin/python`.

Comandos da CLI imprimem JSON sem dados pessoais. Saída zero representa sucesso; não zero representa falha. O comando `verify` comprova **assinatura somente**, não expiração, ativação, revogação ou permissão de operação.

O comando `import` nunca sobrescreve certificado diferente e exige diretório de estado previamente criado e protegido. Não fornecer o mesmo caminho para o certificado recebido e o destino persistido. O diretório pai precisa ser confiável: a proteção da última componente não impede alteração de ancestrais por usuários hostis.

## Git privado e atualização

1. Manter código distribuível no repositório privado do cliente, **sem** código do emissor comercial.
2. Não commitar `*.key`, chaves privadas, certificados de clientes, `.env`, identidades persistentes, banco de servidores ou arquivos de estado. Revisar `git ls-files`, `git status` e `git diff --cached` antes de publicar.
3. Preferir releases por tags assinadas e verificar a assinatura com chave de release confiável **antes** da atualização. Um repositório privado sozinho não autentica a integridade de cada release.
4. Não atualizar software automaticamente e não executar hooks de instalação não revisados. Testar em laboratório antes da instalação em produção.
5. Rotacionar chaves públicas por atualização autenticada do registro e novo SHA-256 aprovado.
6. A consulta automática de versões foi **adiada**: exigirá uma fonte autenticada, opt-in e política de privacidade, com telemetria desabilitada por padrão.

## Limitações relevantes

- Usuário com controle total sobre o Python ou o host pode adulterar o programa/estado; licenciamento offline não oferece proteção absoluta contra cópia.
- SHA-256 por si só não autentica a origem da referência; o hash esperado depende de distribuição segura.
- Verificação de ativação não avalia todos os direitos comerciais; usar o adaptador do Bloco 06 para simulações de entitlement.
- A implementação administrativa de emissão e revogação operacional comercial ainda não foi entregue.
- O modelo Community precisa de fluxo de distribuição próprio e deve permanecer sem chaves privadas.
- Não distribuir o Lynis nem demais ferramentas de terceiros antes de uma revisão formal de suas licenças e obrigações de redistribuição.
- Em produção, é necessário definir a segurança dos diretórios-pai e dos backups, atualização de certificados, recovery de estado e transição de licença.
