# Mudança estrutural de controles

Este documento registra a primeira entrega estrutural. A evolução posterior com contribuições externas, conflitos e medição do Lynis está no [caso de contribuição](CONTRIBUICOES.md).

A implementação desta entrega cobre a família sysctl de valores inteiros em tempo de execução. Os controles iniciais são SG-03-HARDLINKS e SG-03-DMESG. A biblioteca de assinatura, a identidade e a proteção contra replay são as já utilizadas pelo projeto.

| Etapa | Entrega no código | Evidência |
| --- | --- | --- |
| 1. Base de referência | Tag local baseline-controls-v03-20261119 e contratos anteriores | Suíte de compatibilidade entre versões |
| 2. Definição principal | controls/SG-*.json, control_catalog.py e contrato SG00 | Validação estrita e catálogo usado no diagnóstico DMESG |
| 3. Modelo de contribuição | controls/templates e controls/CONTRIBUTING.md | Template consumido pelo mesmo validador |
| 4. Validador | Catalog e controls_cli.py validate | Campos desconhecidos, caminho inválido, versão, edição e tipos recusados |
| 5. Executor comum | sysctl_engine.py | Dois controles executados nas três VMs |
| 6. Journal e propriedade | control_changes, control_events e lock compartilhado | Interrupção, repetição e exclusão mútua com hardlinks legado |
| 7. Autorização | control_broker.py | Assinatura vincula destino, controle, versão, hash, plano e valor inicial |
| 8. Recuperação | sg-controls recover e registros locais assinados | Recuperação sem chave do Controller e recusa de outro boot |
| 9. Verificações | control_plans.health | HTTP, SQLite, PID e comunicação Agent exercitados no laboratório |
| 10. Grupos | plan/execute/reconcile, amostra persistente e fleet_scheduler.py | Falha da piloto, pausa, fila preservada, repetição e rotação |
| 11. Painel e relatórios | Catálogo, revisão e aprovação de plano, lotes e recibos | Testes HTTP e relatórios HTML/JSON |
| 12. Testes comuns | test_control_runtime.py parametrizado e scripts lab | Cenários de falha e homologação com recibos fixados por chave pública |
| 13. Contribuição e release | Template de PR, workflow, homologação e artifact_sign.py | Validação local do workflow e detecção de adulteração de artefato |
| 14. Migração e caminho completo | Instalador versionado com sg-controls e compatibilidade sg-hardlinks | Instalação nas VMs, autorização, aplicação, recuperação e relatório |

## Resultados locais

A suíte executada em Python 3.10, 3.12 e 3.13 registrou 1308 testes aprovados e um ignorado em cada ambiente. A verificação entre versões anteriores e a candidata passou, incluindo auditoria, evidências, replay, recuperação e SQLite.

Os dois controles foram exercitados em Ubuntu 22.04, Ubuntu 24.04 e Debian 13. Nas VMs descartáveis foi configurado um valor inicial diferente para comprovar uma alteração real. Os recibos públicos em controls/homologation registram o valor aplicado e a recuperação. O validador exige assinaturas das identidades públicas do laboratório mantido e cobertura das versões declaradas.

A injeção de interrupção terminou o processo do broker logo depois da escrita no kernel. O journal conservou preparing. A recuperação local restaurou o valor, mesmo com a declaração retirada temporariamente do catálogo instalado. Também foram testadas as colisões de propriedade entre os dois executores e a recusa do backup após reboot.

Uma falha HTTP injetada após a aplicação na piloto pausou o lote e restaurou o parâmetro. A outra VM permaneceu na fila. Uma API HTTP com banco SQLite continuou respondendo durante aplicação e recuperação no Ubuntu 22.04 e no Ubuntu 24.04. Os registros foram preservados, a integridade do banco passou e os PIDs ficaram iguais.

Pelo painel HTTP, o operador preparou e revisou um plano e concluiu um lote. O perfil de consulta teve aprovação e reconciliação recusadas. As verificações automatizadas conferiram o HTML e as rotas HTTP. A aparência em diferentes navegadores continua dependendo de inspeção visual.

## Dependências externas e limites

O workflow foi validado localmente. A execução no GitHub, as regras de revisão, a proteção de tags e a publicação oficial dependem do repositório e das configurações do mantenedor. As chaves de assinatura oficial precisam ser provisionadas como segredos do release. O laboratório usou identidades sintéticas e mantém as chaves privadas fora do pacote.

A edição gratuita permite várias VMs. O gate comercial usa o adaptador SG08 existente, exercitado por testes de licença válida, limite de vagas e adulteração. A aplicação de controles pagos requer o conjunto de licença, ativação, revogação, chaves públicas confiáveis e runtime Pydantic 2. O runtime comercial do Ubuntu 22.04 requer provisionamento compatível, pois o pacote da distribuição pode ser anterior à versão exigida. Os dois controles desta entrega são gratuitos.

A homologação cobre as imagens e os serviços de laboratório descritos. Aplicações de cada cliente exigem suas verificações próprias. A família de arquivos de configuração e a de serviços terão seus executores e cenários de restauração quando forem implementadas.

Uma pausa de lote exige revisão e um novo plano para novas aplicações. reconcile consulta o broker e importa a evidência de recuperação, inclusive a iniciada no console. A recuperação mantém autorização técnica e fica disponível após o vencimento comercial.
