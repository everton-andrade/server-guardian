# Debian 13 CLI — homologação de 02/12/2026

VM limpa da imagem oficial Debian13 genericcloud, sem ambiente gráfico. O Controller instalado executou os três modos via `guardian-executar.py`, com Agent por SSH local e broker privilegiado real.

- Cinco controles sysctl, modos completo/blocos/passo-a-passo, 19 reboots.
- 273 checks HTTP/PostgreSQL em 39 relatórios e 32 checks CLI.
- 123 recibos do broker e 166 respostas Agent com assinaturas verificadas pelos verificadores existentes.
- Rollback persistente; atualização A/B/A de Controller e Agent; atualização adulterada recusada; reinstalação idempotente.
- Conta separada para o broker com comando SSH forçado e sudoers exato; comandos arbitrários, sudo amplo e leitura da chave privada recusados, incluindo teste após reboot.
- Replay, assinatura inválida, servidor incorreto e autorização expirada recusados pelo broker real.
- Coleta desativada após reboot sem apagar dados ou confirmações; auditoria básica assinada continuou funcionando.
- Backup privado de laboratório restaurado com hashes, modos, proprietários e 13 verificações SQLite; PostgreSQL restaurado em banco isolado.

[Baixar entrega com relatório HTML e instruções](../../../release/downloads/server-guardian-debian13-cli-20261202.zip). [Resultado para máquinas](resultado.json), [verificação](verificacao.json) e [seis testes de adulteração](testes-negativos.json).

## Verificação offline a partir da raiz do repositório

Com Python e dependências do módulo00 instalados:

```sh
python docs/qualifications/debian13-cli-20261202/verificar-evidencias.py docs/qualifications/debian13-cli-20261202/evidencias --project-root . --source release/artifacts/server-guardian-sg-base-20261201-01.zip
python docs/qualifications/debian13-cli-20261202/testar-adulteracoes.py --project-root . --source release/artifacts/server-guardian-sg-base-20261201-01.zip
```

O CI revalida evidências e seis rejeições. Não executa novamente a VM. As identidades públicas fornecidas são os pins deste ensaio, não certificação independente do distribuidor.

## Limites

Uma VM emulada genericcloud, sem instalação pela ISO nem qualificação de frota com VMs diferentes. Os grupos de eventos usam o mesmo Agent. A VM foi restaurada entre os modos, sem nova máquina por controle. Cinco controles mantidos; sem novo índice Lynis nem certificação CIS/USG. A API de referência é sintética; aplicações reais precisam de verificações próprias. A versão B só acrescenta marcador de build, sem migração de schema. O backup privado foi procedimento de laboratório, não novo comando CLI do produto nem restauração completa do SO.

A injeção da falha após alteração usa o driver externo e a API de laboratório; o operador do ensaio reinicia essa API para confirmar a saúde após o rollback. Os três modos principais foram executados pela CLI instalada na VM. Ajustes da bancada (alvo systemd, pasta 0700, ordem da fila e sondagem procfs) estão em `evidencias/native/preparation-corrections.json`; os mecanismos do produto foram mantidos.

Fonte congelada SHA256 `2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d`. Runtime do produto sem alterações nesta rodada. O ZIP conserva o registro da entrega local anterior à publicação; a publicação é registrada pelo commit do repositório.
