# SG08 — Bloco 06: adaptador comercial somente consultivo

## Alcance

`modules.module_08.adapters.validate_entitlement()` compõe os verificadores homologados:

1. Confere a assinatura Ed25519 da licença, seu conteúdo e a política temporal.
2. Verifica se o recurso solicitado está contratado e se o servidor cabe no limite.
3. Exige documento de ativação assinado e vínculo à instalação fornecida.
4. Exige lista de revogação assinada e temporalmente vigente; rejeita licenças, ativações e chaves revogadas.
5. Devolve `EntitlementResult` imutável com `.as_dict()` para apresentação e `.event()` para auditoria por um consumidor externo.

Os códigos de retorno estão em `EntitlementStatus`. `commercially_eligible=True` significa somente que os documentos fornecidos satisfazem as verificações comerciais deste adaptador. `operation_permitted` é **sempre False**; não é autorização operacional. O Módulo 00 não é importado, acionado nem alterado. Nenhuma recuperação, rollback ou consulta de evidências depende desta API.

## Contrato de chamada

```python
from modules.module_08.adapters import validate_entitlement

result = validate_entitlement(
    license_document,  # bytes: licença assinada
    trusted_keys,  # Mapping[str, bytes]: chaves públicas autorizadas
    operation="hardening",
    server_id="server-a",
    registered_server_ids=("server-a",),
    installation_id=installation_id,
    activation_document=activation_document,
    revocation_document=revocation_document,
    now=trusted_current_time,  # datetime c/ timezone, opcional
)
public_status = result.as_dict()
audit_event = result.event()
```

A API é **pura**: não lê nem modifica arquivos, bancos de dados, configuração, serviços ou servidores. Os testes usam somente chaves efêmeras e documentos simulados.

## Limitações de segurança e integração futura

- **Não ativar o bloqueio de operações reais neste bloco.** Uma decisão comercial e uma autorização operacional são controles distintos. O Controller precisará orquestrar ambas antes de iniciar novas transações, sem inserir verificações no meio de transações ou na recuperação.
- O Controller é responsável por obter `registered_server_ids` de uma fonte autenticada, coerente com o banco transacional do Bloco 04. Uma lista arbitrária fornecida por cliente não é confiável e pode subcontar vagas.
- O Controller deverá fornecer **a lista de revogação mais recente conhecida**, validada contra o estado monotônico do Bloco 05. Esta API não consulta nem autentica o histórico local de sequências; uma lista antiga, ainda válida, pode parecer atual se um chamador a fornecer isoladamente.
- A versão 1 exige lista de revogação vigente para marcar `commercially_eligible=True`; a ausência de lista produz `revocation_unknown`. A distribuição offline de listas para os clientes ainda precisa de uma política comercial operacional. A ausência ou atraso da lista não altera as funcionalidades de recuperação.
- Esta API verifica a validade da licença fornecida, mas não escolhe, por conta própria, a revisão mais recente de uma cadeia de renovação. O integrador deverá usar o estado homologado no Bloco 05 e rejeitar revisões antigas.
- O resultado não substitui a admissão transacional do Bloco 04, nem garante que duas chamadas concorrentes tenham reservado a mesma vaga; nenhuma operação ou reserva é realizada aqui.
- A edição Community não necessita de licença e **não é implementada neste adaptador**. A futura integração deverá manter o perfil gratuito em uma política separada e auditável, usando sempre os mesmos mecanismos operacionais seguros.
- Os eventos produzidos são dados retornados, não um log gravado. O futuro Controller será responsável por persistência, integridade, correlação, minimização de dados e auditoria.
- A verificação temporal offline depende do relógio fornecido pelo ambiente. Não se promete resistência absoluta a retrocesso de relógio ou adulteração de código local.

## Homologação

Executar `python -m pytest -q modules/module_08/tests` no ambiente virtual do Controller. A execução local com os Blocos 01–05 resultou em **125 passed**, sendo 19 novos testes. A execução no ambiente do cliente ainda é necessária para homologação.
