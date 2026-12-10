# Matriz de testes Rocky para mantenedores

O runner `lab/rocky_qualification.py` reutiliza a instalação, o protocolo assinado, o executor de controles, os testes de persistência, os cenários de falha, os grupos e a aplicação sintética existentes. Não é um instalador de produção nem um auditor CIS.

## Ambiente

Use um host Linux, QEMU x86_64, `qemu-img`, `genisoimage`, OpenSSH e Python com as dependências de testes do módulo 00. A imagem escolhida é Rocky Linux 10.3 x86_64, com requisito x86-64-v3 e Python 3.12. Prepare um wheelhouse compatível com esse Python/arquitetura, contendo as dependências do módulo 00 e de `lab/reference_api/requirements.lock`. O wheelhouse é lido sem acesso ao PyPI dentro das VMs e seus hashes ficam registrados.

Mantenha cache, saída e configurações privadas **fora do repositório**. O manifesto base contém caminhos locais dos programas, por exemplo:

```json
{
  "qemu": "/usr/bin/qemu-system-x86_64",
  "qemu_img": "/usr/bin/qemu-img",
  "firmware": "/usr/share/qemu",
  "library_path": ""
}
```

Adapte os caminhos ao seu host e confirme o diretório de BIOS/firmware do QEMU. `genisoimage` precisa estar no mesmo diretório dos executáveis, conforme o preparador compartilhado. O ZIP de entrada precisa de `release-manifest.json` válido, como os artefatos gerados pelo projeto.

O preparador gera as chaves de host e fixa a confiança SSH antes da primeira conexão. As contas têm sudo de laboratório; esta configuração não homologa privilégio mínimo para clientes. O processo usa no máximo dois convidados temporários, com 1536 MiB cada. Preserve separadamente suas bases de referência e backups.

## Executar

Escolha diretórios novos para a primeira rodada. Substitua os caminhos abaixo:

```sh
python3 lab/rocky_qualification.py --lab \
  --base-manifest /caminho/qemu.json \
  --artifact /caminho/server-guardian.zip \
  --wheelhouse /caminho/wheels-cp312 \
  --image-cache /caminho/cache-rocky \
  --output /caminho/rodada-rocky \
  --scenario combined
```

Depois use os mesmos argumentos com `--resume` e execute, sequencialmente, `--scenario individual`, `faults`, `groups`, `pair` e `password`. A retomada exige o mesmo artefato; não substitua o ZIP silenciosamente durante uma rodada. Resultados individuais já aprovados podem ser preservados na retomada.

Reserve as portas locais 18880, 32331/32332 e 19331/19332/19333/19335. O transporte temporário de pacotes encaminha apenas os repositórios oficiais HTTPS BaseOS/AppStream; mantém verificação GPG dos RPMs pela chave da imagem e não altera os arquivos de repositório do convidado. A imagem tem SHA-256 publicado e fixado no runner. Isso não equivale à verificação independente da assinatura do manifesto de imagem.

## O que cada cenário verifica

| Cenário | Escopo |
|---|---|
| `combined` | Cinco controles pelo plano/executor existente, aplicação em conjunto, reboot, recuperação e novo reboot; API e SQL preservados. |
| `individual` | Um controle por vez, com aplicação, repetição, persistência, rollback e retorno aos valores nativos; demais controles permanecem inalterados. |
| `faults` | Replay, assinatura alterada, interrupção após escrita, recuperação pela declaração salva, conflitos com o executor legado, mudança após aprovação, declaração ausente, edição externa e recuperação local sem chave do Controller. |
| `groups` | Dois Agents distintos, falha semântica no piloto mantendo o outro alvo na fila, execução progressiva, verificação por reboot e recuperação do grupo. |
| `pair` | Controller e Agent em VMs Rocky diferentes; chaves do Controller geradas dentro da VM, confiança explícita, auditoria remota, plano/aplicação privilegiada e rollback assinados, reinícios dos dois lados e recusas de autorização. |
| `password` | Política independente com PAM nativo, trocas como root e como usuário sem privilégios, rejeição sem modificar a senha, persistência, rollback, remoção da conta temporária e API/SQL preservados. Continua experimental. |

O cenário `pair` usa um cadastro novo de laboratório e preserva a política anterior para limpeza. Não implementa rotação de Controller para clientes. A conexão entre VMs usa NAT QEMU e portas encaminhadas; redes corporativas, firewalld ativo e DNSSEC/DoT precisam de testes próprios.

## Isolamento e resultados

Cada cenário restaura um **checkpoint preparado limpo**, com dependências e aplicação de teste instaladas e sem política Guardian aplicada. As identidades desse checkpoint são mantidas. Isso verifica independência das alterações, mas não equivale a reinstalar o sistema e gerar identidades novas em cada caso. O exportador antigo de homologação completa não teve suas exigências reduzidas.

Os fixtures tornam os valores deliberadamente divergentes para provar que os arquivos persistentes funcionam. São removidos na recuperação. Eles não representam pontuação Lynis nem o estado inicial de um cliente.

As verificações HTTP/SQL avaliam dados, contratos, autorização, isolamento, idempotência e transações da aplicação sintética. Resposta HTTP 200 sozinha não aprova o teste. SELinux deve continuar Enforcing e a política criptográfica DEFAULT; configurações diferentes bloqueiam o runner.

Em falha, os convidados são desligados e os discos/journals ficam disponíveis para diagnóstico. Não reinicie a matriz sobre um estado parcialmente alterado sem revisar o erro e o checkpoint. Depois da exportação e verificação das evidências públicas, remova os discos, seeds, chaves e ambientes temporários. Nunca publique a pasta `nodes`, o Controller privado, os arquivos de credenciais da API ou bases de contas.

Consulte o relatório da rodada para saber quais cenários realmente passaram. Testes locais, resultados nativos, assinaturas e funcionalidades ainda bloqueadas são evidências diferentes. A matriz não habilita automaticamente senhas pelo broker, firewall, DNSSEC/DoT, FIPS ou USG.
