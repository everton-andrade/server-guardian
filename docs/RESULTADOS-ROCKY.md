# Resultados Rocky Linux 10.3 — revisão de laboratório

**Atualização de 27/11/2026:** a pendência dos recibos 1.2.0 foi resolvida na [homologação completa do catálogo](RESULTADOS-HOMOLOGACAO-1.2.0.md). O relato abaixo conserva o estado histórico de 25/11/2026.

Rodada de 25/11/2026. Os 10 cenários nativos passaram. **A release geral continua bloqueada** pela falta de recibos da declaração 1.2.0 para todas as plataformas anunciadas. O validador de homologação foi preservado; evidências 1.1.0 não foram renomeadas nem tratadas como testes de 1.2.0. A publicação fica em uma branch de revisão, sem tag ou promoção automática para clientes.

## O que passou

- Cinco controles, individualmente e em um lote completo: aplicação, repetição, persistência após reboot, rollback e restauração dos valores originais. Nos testes individuais, os outros quatro parâmetros permaneceram inalterados e os fixtures foram removidos antes de um terceiro boot.
- Falhas: replay, resposta alterada, interrupção após escrita, declaração salva, conflito com executor legado, mudança após aprovação, declaração ausente, edição externa e recuperação local sem chave do Controller.
- Grupo de dois Agents: falha semântica no piloto preservando a fila, progressão por alvo, reboot e recuperação do grupo.
- Controller e Agent em VMs distintas: identidades e chaves próprias, auditoria remota, aplicação privilegiada e recuperação assinadas; reinicialização dos dois lados e recusas de autorização. A chave privada do Controller foi gerada dentro de sua VM.
- PAM nativo: trocas de senha como root e usuário sem privilégios, recusa sem alterar senha, aceitação de senha adequada, novo boot, rollback, limpeza da conta temporária e preservação das bases de contas. Continua experimental e bloqueado no executor de produção.
- Aplicação sintética FastAPI/PostgreSQL: 59 relatórios e 413 verificações HTTP/SQL aprovadas ao longo dos ciclos. Um HTTP 200 isolado não aprova o teste.

SELinux permaneceu **Enforcing** e a política criptográfica **DEFAULT**. Foram verificadas 108 evidências únicas do broker, 32 respostas assinadas do Agent e 30 boot IDs distintos nos recibos.

## Regressão local

| Python | Aprovados | Ignorados |
|---|---:|---:|
| 3.10 | 1622 | 3 |
| 3.12 | 1622 | 3 |
| 3.13 | 1622 | 3 |

Os três skips locais correspondem a dois módulos de integração sem PostgreSQL no host e uma leitura de procfs indisponível neste ambiente. O PostgreSQL foi exercitado nativamente na VM pela aplicação de referência; isso não transforma os skips locais em testes executados. Os workflows do GitHub têm PostgreSQL próprio para a integração.

## Correções encontradas durante o ensaio

A unidade da API ordenava sua inicialização depois do PostgreSQL, mas não requeria que o serviço fosse iniciado. No Rocky, o pacote deixa esse serviço desabilitado por padrão: a API funcionava logo depois da instalação e falhava após reboot. A dependência explícita de `postgresql.service` corrigiu o problema e foi exercitada nos novos boots.

O laboratório também podia interpretar o encerramento antecipado do SSH durante `poweroff` como falha. Agora exige a saída real do processo QEMU: falha de SSH com VM ainda ativa continua sendo erro. Houve ainda correção da normalização de quebras de linha na leitura das políticas nativas. Nenhum mecanismo criptográfico ou de autorização foi reimplementado.

## Proveniência e limites

Artefato nativo testado: `764cb7a54f0642fa8b4c4c89f03b59846409087e67bcd054c2d3db27b9fe87a5`. A publicação acrescenta documentação, verificadores e ajustes do laboratório; `sources.json` vincula os arquivos de execução testados, declarações e probe de senhas. O manifesto do pacote final cobre seu próprio conteúdo. O ensaio de instalação/atualização do pacote final é local, sem equivalência com nova homologação nativa completa.

A imagem oficial fixada e o SHA-256 estão no [manifesto da matriz](qualifications/rocky-10.3/matrix.json). Foi conferido o checksum publicado por HTTPS; não houve verificação independente da assinatura GPG do manifesto de imagem. As instalações DNF preservaram a verificação GPG dos RPMs. As versões nativas constam do [inventário de dependências](qualifications/rocky-10.3/reports/package-provenance/rocky-a.json) e dos registros de instalação preservados.

Cada caso restaura um checkpoint de disco preparado, com dependências e aplicação instaladas e sem hardening aplicado; identidades são mantidas. Isso não equivale a reinstalar o sistema com novas identidades por caso. A topologia usa NAT/portas encaminhadas e cadastro novo de laboratório, não rotação de Controller ou rede empresarial.

Sem nova medição Lynis, certificação CIS/USG, auditoria de aplicações do cliente ou qualificação de todos os subconjuntos possíveis. A imagem tinha firewalld inativo; regras e DNS foram preservados. Rocky 9, RHEL e AlmaLinux não são alvos homologados por esta rodada. Senhas corporativas/SSSD/AD, login interativo, faillock, expiração, FIPS e integração produtiva de novos tipos de arquivo continuam pendentes.

## Reproduzir e verificar

Veja a [matriz para mantenedores](ROCKY-TESTES.md). A exportação inclui somente relatórios públicos; discos, seeds, contas, credenciais e chaves privadas ficam fora do Git.

```sh
python3 -m lab.verify_rocky_qualification docs/qualifications/rocky-10.3
python3 -m lab.verify_rocky_qualification docs/qualifications/rocky-10.3 --check-source "$PWD"
```

O primeiro comando verifica o registro histórico exportado. O segundo também exige igualdade dos arquivos de execução com a rodada; alterações futuras devem produzir uma nova qualificação em vez de editar os hashes históricos. [Resultado para máquinas](RESULTADOS-ROCKY.json).
