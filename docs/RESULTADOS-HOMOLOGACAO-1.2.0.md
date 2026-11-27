# Homologação do catálogo 1.2.0 — 27/11/2026

Os cinco controles integrados passaram em **Ubuntu Server 22.04, Ubuntu Server 24.04, Debian 13 e Rocky Linux 10.3**, em VMs novas. Foram concluídas **20 combinações controle/plataforma**. A falta de recibos 1.2.0 que bloqueava o empacotamento foi resolvida com testes novos; o validador de homologação e os coletores anteriores não foram relaxados.

| Plataforma | Controles | Reboots por VM | Resultado |
|---|---:|---:|---|
| Ubuntu Server 24.04 amd64 | 5 | 3 | Aprovado |
| Ubuntu Server 22.04 amd64 | 5 | 3 | Aprovado |
| Debian 13 amd64 | 5 | 3 | Aprovado |
| Rocky Linux 10.3 x86_64/x86-64-v3 | 5 | 3 | Aprovado |

## O que foi executado

Uma VM nova por plataforma, com identidades próprias de Agent e broker. O Controller de laboratório já fixado foi reutilizado. Os cinco recursos foram aplicados juntos, a partir de valores deliberadamente divergentes, e repetidos para verificar idempotência. Houve reboot, confirmação da persistência, rollback, segundo reboot, recuperação local e remoção dos fixtures. Um terceiro reboot confirmou os valores nativos sem os arquivos de teste.

Os boot IDs da aplicação foram comparados aos recibos assinados nas fases correspondentes. A aplicação sintética FastAPI/PostgreSQL teve **28 relatórios aprovados e 196 verificações HTTP/SQL** ao longo dos ciclos. Foram verificadas **160 evidências únicas do broker e 28 respostas assinadas do Agent**, usando os verificadores existentes.

O conjunto de confiança mantém as identidades históricas e acrescenta aliases dos novos brokers. Os recibos 1.0.0/1.1.0 não foram alterados, renomeados nem reassinados. As declarações, versões, plataformas, valores anteriores, repetição e restauração precisam satisfazer `tools/validate_homologation.py` antes da geração do pacote.

## Proveniência

Artefato de execução usado nas quatro plataformas: `cdc1ce012f4f49003f56ecf6a8a05d78912858bd28004175bf25b818799cc521`. As fontes de execução e declarações correntes foram comparadas ao seu manifesto, arquivo por arquivo. A entrega final acrescenta procedimentos, documentação e evidências públicas; não muda os mecanismos de criptografia, autorização, broker ou evidência. Consulte [fontes e hashes](qualifications/catalog-1.2.0/sources.json) e [resultado para máquinas](qualifications/catalog-1.2.0/summary.json).

As imagens oficiais e os checksums publicados estão registrados por plataforma. Pacotes mantiveram as verificações de assinatura. A conferência de imagens por HTTPS/checksum não equivale à verificação independente da assinatura do manifesto. Os inventários de dependências constam dos relatórios de cada plataforma.

## Escopo e limites

Esta é a homologação de laboratório dos **cinco controles do catálogo**, em lote, nas versões indicadas. Não é certificação CIS/USG, nova medição Lynis, teste de todas as combinações possíveis ou garantia para aplicações de clientes. A rodada anterior do [Rocky](RESULTADOS-ROCKY.md) complementa os casos isolados, grupos, separação Controller/Agent e falhas daquele ambiente.

Senhas/PAM, firewalld, SSH, DNSSEC/DoT, FIPS e outros experimentos não são liberados automaticamente por estes recibos. A aplicação é sintética; seus testes não qualificam integrações financeiras nem rotinas de restauração de banco do cliente. Preserve console, backups e verificações próprias do grupo ao testar uma carga diferente.

A regressão Python, os testes reais de PostgreSQL e o empacotamento são gates adicionais do CI. A instalação dos dois papéis, atualização, preservação do estado e rollback do pacote final também são verificados localmente; esse ensaio local não substitui os reboots nativos. Uma tag/release assinada continua sendo uma etapa própria de distribuição.

## Conferir e repetir

```sh
PYTHONPATH=tools:sg-module00-controller-agent-v0.1 python3 tools/validate_homologation.py
(cd docs/qualifications/catalog-1.2.0 && sha256sum -c SHA256SUMS)
```

As hashes verificam conteúdo, não autenticam sozinhas o autor. O estado do CI e a revisão Git identificam a publicação. Veja [como reproduzir a homologação](HOMOLOGACAO.md) e [como começar os testes](../TESTAR.md).
