# Pastas de companies

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>companies até companies/commerce/sectors</summary>

```mermaid
flowchart TD
    D0["companies"]
    D1["audit"]
    D0 --> D1
    D2["sectors"]
    D1 --> D2
    D3["assurance"]
    D2 --> D3
    D4["tools"]
    D3 --> D4
    D5["compliance"]
    D2 --> D5
    D6["data"]
    D5 --> D6
    D7["debian_security"]
    D2 --> D7
    D8["diagnostics"]
    D2 --> D8
    D9["modules"]
    D8 --> D9
    D10["module_02"]
    D9 --> D10
    D11["adapters"]
    D10 --> D11
    D12["evidence"]
    D10 --> D12
    D13["evidence"]
    D2 --> D13
    D14["modules"]
    D13 --> D14
    D15["module_07"]
    D14 --> D15
    D16["commerce"]
    D0 --> D16
    D17["sectors"]
    D16 --> D17
```

</details>

<details><summary>companies/commerce/sectors/billing até companies/labs/sectors/validation/debian13/rede</summary>

```mermaid
flowchart TD
    D0["companies"]
    D16["commerce"]
    D0 --> D16
    D17["sectors"]
    D16 --> D17
    D18["billing"]
    D17 --> D18
    D19["invoicing"]
    D17 --> D19
    D20["license_presentation"]
    D17 --> D20
    D21["modules"]
    D20 --> D21
    D22["module_01"]
    D21 --> D22
    D23["adapters"]
    D22 --> D23
    D24["models"]
    D22 --> D24
    D25["labs"]
    D0 --> D25
    D26["examples"]
    D25 --> D26
    D27["sectors"]
    D25 --> D27
    D28["acceptance"]
    D27 --> D28
    D29["tools"]
    D28 --> D29
    D30["replicas"]
    D27 --> D30
    D31["scenario"]
    D27 --> D31
    D32["synthetic"]
    D27 --> D32
    D33["validation"]
    D27 --> D33
    D34["debian13"]
    D33 --> D34
    D35["rede"]
    D34 --> D35
```

</details>

<details><summary>companies/labs/sectors/validation/hardware até companies/platform/sectors/hardening/modules/module_03/block02</summary>

```mermaid
flowchart TD
    D0["companies"]
    D25["labs"]
    D0 --> D25
    D27["sectors"]
    D25 --> D27
    D33["validation"]
    D27 --> D33
    D36["hardware"]
    D33 --> D36
    D37["referencias"]
    D33 --> D37
    D38["response45"]
    D33 --> D38
    D39["vigilia"]
    D33 --> D39
    D40["pentest"]
    D0 --> D40
    D41["sectors"]
    D40 --> D41
    D42["scenarios"]
    D41 --> D42
    D43["platform"]
    D0 --> D43
    D44["sectors"]
    D43 --> D44
    D45["control_plane"]
    D44 --> D45
    D46["contracts"]
    D45 --> D46
    D47["tools"]
    D45 --> D47
    D48["usg_integration"]
    D47 --> D48
    D49["hardening"]
    D44 --> D49
    D50["modules"]
    D49 --> D50
    D51["module_03"]
    D50 --> D51
    D52["adapters"]
    D51 --> D52
    D53["block02"]
    D51 --> D53
```

</details>

<details><summary>companies/platform/sectors/hardening/modules/module_03/detectors até companies/platform/sectors/people/tools/saas/training</summary>

```mermaid
flowchart TD
    D0["companies"]
    D43["platform"]
    D0 --> D43
    D44["sectors"]
    D43 --> D44
    D49["hardening"]
    D44 --> D49
    D50["modules"]
    D49 --> D50
    D51["module_03"]
    D50 --> D51
    D54["detectors"]
    D51 --> D54
    D55["evidence"]
    D51 --> D55
    D56["kernel_baseline"]
    D51 --> D56
    D57["planners"]
    D51 --> D57
    D58["policies"]
    D51 --> D58
    D59["privileged_read"]
    D51 --> D59
    D60["interface"]
    D44 --> D60
    D61["modules"]
    D60 --> D61
    D62["module_01"]
    D61 --> D62
    D63["adapters"]
    D62 --> D63
    D64["cli"]
    D62 --> D64
    D65["models"]
    D62 --> D65
    D66["reports"]
    D62 --> D66
    D67["views"]
    D62 --> D67
    D68["people"]
    D44 --> D68
    D69["tools"]
    D68 --> D69
    D70["saas"]
    D69 --> D70
    D71["training"]
    D70 --> D71
```

</details>

<details><summary>companies/platform/sectors/saas até companies/response/sectors/incidents</summary>

```mermaid
flowchart TD
    D0["companies"]
    D43["platform"]
    D0 --> D43
    D44["sectors"]
    D43 --> D44
    D72["saas"]
    D44 --> D72
    D73["tools"]
    D72 --> D73
    D74["saas"]
    D73 --> D74
    D75["standards"]
    D44 --> D75
    D76["response"]
    D0 --> D76
    D77["sectors"]
    D76 --> D77
    D78["incidents"]
    D77 --> D78
```

</details>

- [companies](../../companies) — Localizar a empresa responsável por cada setor. **audit, commerce, labs, pentest, platform, response**.

## audit

- [companies/audit](../../companies/audit) — Auditar configurações e evidências. **audit**.
- [companies/audit/sectors](../../companies/audit/sectors) — Organizar as implementações da empresa. **audit**.
- [companies/audit/sectors/assurance](../../companies/audit/sectors/assurance) — Verificar garantias e artefatos. **audit**.
- [companies/audit/sectors/assurance/tools](../../companies/audit/sectors/assurance/tools) — Acessar ferramentas de operação, validação e manutenção. **audit**.
- [companies/audit/sectors/compliance](../../companies/audit/sectors/compliance) — Avaliar critérios de conformidade. **audit**.
- [companies/audit/sectors/compliance/data](../../companies/audit/sectors/compliance/data) — Armazenar referências e licenças dos perfis de conformidade. **audit**.
- [companies/audit/sectors/debian_security](../../companies/audit/sectors/debian_security) — Diagnosticar a postura do Debian. **audit**.
- [companies/audit/sectors/diagnostics](../../companies/audit/sectors/diagnostics) — Coletar observações para diagnóstico. **audit**.
- [companies/audit/sectors/diagnostics/modules](../../companies/audit/sectors/diagnostics/modules) — Consultar módulos numerados e seus pontos de compatibilidade. **audit**.
- [companies/audit/sectors/diagnostics/modules/module_02](../../companies/audit/sectors/diagnostics/modules/module_02) — Diagnóstico de inventário. **audit**.
- [companies/audit/sectors/diagnostics/modules/module_02/adapters](../../companies/audit/sectors/diagnostics/modules/module_02/adapters) — Adaptar entradas e integrações do módulo. **audit**.
- [companies/audit/sectors/diagnostics/modules/module_02/evidence](../../companies/audit/sectors/diagnostics/modules/module_02/evidence) — Produzir ou conservar evidência verificável. **audit**.
- [companies/audit/sectors/evidence](../../companies/audit/sectors/evidence) — Produzir ou conservar evidência verificável. **audit**.
- [companies/audit/sectors/evidence/modules](../../companies/audit/sectors/evidence/modules) — Consultar módulos numerados e seus pontos de compatibilidade. **audit**.
- [companies/audit/sectors/evidence/modules/module_07](../../companies/audit/sectors/evidence/modules/module_07) — Evidências. **audit**.

## commerce

- [companies/commerce](../../companies/commerce) — Licenciamento e simulação financeira. **commerce**.
- [companies/commerce/sectors](../../companies/commerce/sectors) — Organizar as implementações da empresa. **commerce**.
- [companies/commerce/sectors/billing](../../companies/commerce/sectors/billing) — Simular mensalidades e reconciliação. **commerce**.
- [companies/commerce/sectors/invoicing](../../companies/commerce/sectors/invoicing) — Registrar documentos fiscais simulados. **commerce**.
- [companies/commerce/sectors/license_presentation](../../companies/commerce/sectors/license_presentation) — Apresentar o estado da licença. **commerce**.
- [companies/commerce/sectors/license_presentation/modules](../../companies/commerce/sectors/license_presentation/modules) — Consultar módulos numerados e seus pontos de compatibilidade. **commerce**.
- [companies/commerce/sectors/license_presentation/modules/module_01](../../companies/commerce/sectors/license_presentation/modules/module_01) — Apresentação e modelos. **commerce**.
- [companies/commerce/sectors/license_presentation/modules/module_01/adapters](../../companies/commerce/sectors/license_presentation/modules/module_01/adapters) — Adaptar entradas e integrações do módulo. **commerce**.
- [companies/commerce/sectors/license_presentation/modules/module_01/models](../../companies/commerce/sectors/license_presentation/modules/module_01/models) — Representar dados do domínio. **commerce**.

## labs

- [companies/labs](../../companies/labs) — Construir bancadas e reproduzir ensaios. **labs**.
- [companies/labs/examples](../../companies/labs/examples) — Consultar exemplos da API pública do Labs. **labs**.
- [companies/labs/sectors](../../companies/labs/sectors) — Organizar as implementações da empresa. **labs**.
- [companies/labs/sectors/acceptance](../../companies/labs/sectors/acceptance) — Executar verificações de aceitação. **labs**.
- [companies/labs/sectors/acceptance/tools](../../companies/labs/sectors/acceptance/tools) — Acessar ferramentas de operação, validação e manutenção. **labs**.
- [companies/labs/sectors/replicas](../../companies/labs/sectors/replicas) — Preparar réplicas a partir de um perfil revisado. **labs**.
- [companies/labs/sectors/scenario](../../companies/labs/sectors/scenario) — Revisar cenários do cliente. **labs**.
- [companies/labs/sectors/synthetic](../../companies/labs/sectors/synthetic) — Gerar dados fictícios por setor. **labs**.
- [companies/labs/sectors/validation](../../companies/labs/sectors/validation) — Validar operações ou documentos. **labs**.
- [companies/labs/sectors/validation/debian13](../../companies/labs/sectors/validation/debian13) — Homologar hardening Debian. **labs**.
- [companies/labs/sectors/validation/debian13/rede](../../companies/labs/sectors/validation/debian13/rede) — Consultar README.md, comparar.py. **labs**.
- [companies/labs/sectors/validation/hardware](../../companies/labs/sectors/validation/hardware) — Ensaiar falhas de periféricos virtuais. **labs**.
- [companies/labs/sectors/validation/referencias](../../companies/labs/sectors/validation/referencias) — Executar verificações locais comparáveis. **labs**.
- [companies/labs/sectors/validation/response45](../../companies/labs/sectors/validation/response45) — Validar resposta e recuperação. **labs**.
- [companies/labs/sectors/validation/vigilia](../../companies/labs/sectors/validation/vigilia) — Registrar observações de integridade. **labs**.

## pentest

- [companies/pentest](../../companies/pentest) — Catalogar cenários defensivos. **pentest**.
- [companies/pentest/sectors](../../companies/pentest/sectors) — Organizar as implementações da empresa. **pentest**.
- [companies/pentest/sectors/scenarios](../../companies/pentest/sectors/scenarios) — Definir cenários e critérios de observação. **pentest**.

## platform

- [companies/platform](../../companies/platform) — Operar o sistema, Controller, Agent e serviços SaaS. **platform**.
- [companies/platform/sectors](../../companies/platform/sectors) — Organizar as implementações da empresa. **platform**.
- [companies/platform/sectors/control_plane](../../companies/platform/sectors/control_plane) — Operar frota, planos e campanhas. **platform**.
- [companies/platform/sectors/control_plane/contracts](../../companies/platform/sectors/control_plane/contracts) — Definir interfaces e contratos. **platform**.
- [companies/platform/sectors/control_plane/tools](../../companies/platform/sectors/control_plane/tools) — Acessar ferramentas de operação, validação e manutenção. **platform**.
- [companies/platform/sectors/control_plane/tools/usg_integration](../../companies/platform/sectors/control_plane/tools/usg_integration) — Preparar e importar avaliações USG. **platform**.
- [companies/platform/sectors/hardening](../../companies/platform/sectors/hardening) — Instalar componentes privilegiados e conferir os ciclos publicados. **platform**.
- [companies/platform/sectors/hardening/modules](../../companies/platform/sectors/hardening/modules) — Consultar módulos numerados e seus pontos de compatibilidade. **platform**.
- [companies/platform/sectors/hardening/modules/module_03](../../companies/platform/sectors/hardening/modules/module_03) — Hardening do sistema. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/adapters](../../companies/platform/sectors/hardening/modules/module_03/adapters) — Adaptar entradas e integrações do módulo. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/block02](../../companies/platform/sectors/hardening/modules/module_03/block02) — Implementar o contrato do bloco 02. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/detectors](../../companies/platform/sectors/hardening/modules/module_03/detectors) — Detectar o estado do controle. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/evidence](../../companies/platform/sectors/hardening/modules/module_03/evidence) — Produzir ou conservar evidência verificável. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/kernel_baseline](../../companies/platform/sectors/hardening/modules/module_03/kernel_baseline) — Conciliar o estado de referência do kernel. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/planners](../../companies/platform/sectors/hardening/modules/module_03/planners) — Preparar planos para revisão. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/policies](../../companies/platform/sectors/hardening/modules/module_03/policies) — Definir políticas aceitas. **platform**.
- [companies/platform/sectors/hardening/modules/module_03/privileged_read](../../companies/platform/sectors/hardening/modules/module_03/privileged_read) — Verificar leituras privilegiadas. **platform**.
- [companies/platform/sectors/interface](../../companies/platform/sectors/interface) — Orientar e apresentar resultados ao operador. **platform**.
- [companies/platform/sectors/interface/modules](../../companies/platform/sectors/interface/modules) — Consultar módulos numerados e seus pontos de compatibilidade. **platform**.
- [companies/platform/sectors/interface/modules/module_01](../../companies/platform/sectors/interface/modules/module_01) — Apresentação e modelos. **platform**.
- [companies/platform/sectors/interface/modules/module_01/adapters](../../companies/platform/sectors/interface/modules/module_01/adapters) — Adaptar entradas e integrações do módulo. **platform**.
- [companies/platform/sectors/interface/modules/module_01/cli](../../companies/platform/sectors/interface/modules/module_01/cli) — Receber comandos do operador. **platform**.
- [companies/platform/sectors/interface/modules/module_01/models](../../companies/platform/sectors/interface/modules/module_01/models) — Representar dados do domínio. **platform**.
- [companies/platform/sectors/interface/modules/module_01/reports](../../companies/platform/sectors/interface/modules/module_01/reports) — Gerar ou guardar relatórios. **platform**.
- [companies/platform/sectors/interface/modules/module_01/views](../../companies/platform/sectors/interface/modules/module_01/views) — Exibir resultados. **platform**.
- [companies/platform/sectors/people](../../companies/platform/sectors/people) — Administrar treinamento de pessoas. **platform**.
- [companies/platform/sectors/people/tools](../../companies/platform/sectors/people/tools) — Acessar ferramentas de operação, validação e manutenção. **platform**.
- [companies/platform/sectors/people/tools/saas](../../companies/platform/sectors/people/tools/saas) — Operar serviços e organizações. **platform**.
- [companies/platform/sectors/people/tools/saas/training](../../companies/platform/sectors/people/tools/saas/training) — Preparar e avaliar exercícios educativos. **platform**.
- [companies/platform/sectors/saas](../../companies/platform/sectors/saas) — Operar serviços e organizações. **platform**.
- [companies/platform/sectors/saas/tools](../../companies/platform/sectors/saas/tools) — Acessar ferramentas de operação, validação e manutenção. **platform**.
- [companies/platform/sectors/saas/tools/saas](../../companies/platform/sectors/saas/tools/saas) — Operar serviços e organizações. **platform**.
- [companies/platform/sectors/standards](../../companies/platform/sectors/standards) — Selecionar normas e prioridades. **platform**.

## response

- [companies/response](../../companies/response) — Atender incidentes autorizados. **response**.
- [companies/response/sectors](../../companies/response/sectors) — Organizar as implementações da empresa. **response**.
- [companies/response/sectors/incidents](../../companies/response/sectors/incidents) — Registrar e acompanhar casos. **response**.
