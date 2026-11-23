# Aceitação da API de referência — 20/11/2026

A aplicação FastAPI/PostgreSQL passou no ciclo real de aplicação e recuperação dos cinco controles sysctl 1.1.0, em Ubuntu 22.04, Ubuntu 24.04 e Debian 13. Nenhuma conta externa ou operação financeira real foi usada.

| Sistema | Python nativo | PostgreSQL nativo | Integração da aplicação |
|---|---|---|---|
| Ubuntu 22.04.5 LTS | 3.10.12 | 14.24 | 19 testes aprovados |
| Ubuntu 24.04.5 LTS | 3.12.3 | 16.15 | 19 testes aprovados |
| Debian 13 | 3.13.5 | 17.11 | 19 testes aprovados |

A regressão do Guardian passou em Python 3.10, 3.12 e 3.13: 1.396 testes aprovados e dois conjuntos não executados em cada ambiente. Um skip já existia; o outro corresponde à suíte da aplicação, cujas dependências e banco são isolados. A suíte da aplicação foi executada separadamente nas três VMs, sem skips. Há um aviso de depreciação do backend HTTPX do TestClient; o conjunto de dependências testado está fixado nos lockfiles.

## Ciclo físico concluído

Foram usados os discos e identidades existentes, com Controller no host e Agents/brokers nas VMs. Cada VM recebeu os cinco controles: DMESG, FIFOS, HARDLINKS, KPTR e SUID-DUMPS. Foram realizados seis reboots reais: um após aplicação e outro após recuperação em cada VM.

As verificações passaram na baseline, após aplicação, após reboot, após rollback com reboot e após ensaio de backup. Cada etapa executou sete cenários HTTP/SQL: disponibilidade, dados persistidos, autenticação/isolamento, concorrência/idempotência, falhas do provedor, webhook/estorno e invariantes do banco. A chave de pagamento e o evento de webhook da baseline continuaram deduplicados após os reboots. Novas operações também funcionaram.

O ensaio de grupo usou KPTR como controle da piloto. Uma resposta HTTP 200 com valor de pedido incorreto provocou pausa e recuperação da piloto; as outras duas VMs permaneceram na fila. A injeção alterou somente a resposta do proxy de teste, preservando os dados reais da aplicação. O grupo de sucesso avançou uma VM por vez, após verificar reboot, persistência e saúde. Os outros quatro controles foram exercitados pelo executor comum no laboratório, sem constituir uma nova operação atômica de múltiplos controles em produção.

O backup lógico foi restaurado em um banco separado em cada VM. As nove tabelas foram comparadas por conteúdo, incluindo migrações, idempotência e eventos. O banco temporário foi removido; o banco ativo e os registros criados durante os testes foram preservados. As fixtures de sysctl foram removidas após a comprovação de recuperação e os valores nativos foram restaurados.

## Correções encontradas nos ensaios

- Dependências foram resolvidas a partir do Python 3.10, evitando versões incompatíveis com Ubuntu 22.04.
- O instalador atribui permissões explícitas ao código para execução pelo usuário de serviço, inclusive quando o arquivo de origem é 0600.
- A aceitação usa o usuário sg_reference para respeitar autenticação peer do PostgreSQL; não foi necessário afrouxar a autenticação.
- Leituras administrativas de sysctl no laboratório usam sudo, pois alguns arquivos em /proc/sys não são legíveis pelo usuário de transporte.
- O novo probe http_json é incluído na instalação do Guardian e recusa redirects, arquivos de credenciais inseguros, respostas excessivas e conteúdo incompatível.

O laboratório precisou de transporte temporário para obter pacotes oficiais e de recuperação após esgotamento do disco do host durante a preparação. Os transportes temporários foram removidos e os repositórios Debian foram restaurados. Esses incidentes de preparação não foram contados como homologação de hardening; o ciclo aprovado ocorreu depois das correções.

## Evidências e limites

Rodada aprovada: reference-api-efdf4d0c-30bb-4d17-abea-f5cdc135616b. Build da aplicação: b71ae765124b2eb7a2ca. Os relatórios individuais possuem boot_id, versões, resultados e observações SQL. Os recibos do broker conservam suas assinaturas e foram verificados pelo cliente existente. Os relatórios da aplicação são observações do laboratório e não substituem esses recibos.

Foram validados instalação nativa, contratos, persistência e recuperação nesta aplicação e nestes sistemas. Isso não certifica APIs de clientes, bancos externos, armazenamento físico, desastre completo ou carga de produção. O roteiro k6 está disponível, mas não foi executado como benchmark. As latências funcionais incluem timeouts intencionais. A interface interativa é /docs; seus assets padrão do Swagger usam CDN.

O workflow de API usa PostgreSQL 16 e é requisito do empacotamento no GitHub Actions. A configuração foi verificada localmente; a execução hospedada depende da publicação futura do repositório. Nenhum repositório remoto foi publicado nesta tarefa.

Consulte [instalação e operação](reference_api/README.md) e [laboratório reutilizável](README.md). Dados, discos, backups e credenciais privados do laboratório não integram o ZIP de código ou as evidências públicas.
