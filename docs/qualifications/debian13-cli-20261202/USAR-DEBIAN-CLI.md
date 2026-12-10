# Debian 13 CLI — instalação e uso

Comece pelo relatório `relatorio.html`. Esta entrega usa a mesma fonte congelada do Debian GUI e contém apenas evidências públicas. Discos, chaves e bancos privados da bancada ficam fora do ZIP.

## Preparar o código

No Debian 13 da sua VM de teste, depois de extrair esta entrega:

```bash
sha256sum -c SHA256SUMS
sudo apt-get update
sudo apt-get install -y python3-venv python3-cryptography openssh-client openssh-server unzip
python3 -m zipfile -e server-guardian.zip codigo
cd codigo/server-guardian
python3 guardian-install.py --prefix "$HOME/.local/share/sg-controller" install --source "$PWD" --role controller
```

Instale o papel Agent na máquina que será auditada, com outro prefixo e `--role agent`. O mesmo Debian pode hospedar os dois papéis, como nesta bancada. Em máquinas diferentes, confirme primeiro as identidades SSH pelo console. Não copie chaves privadas do Controller para o Agent.

Siga `codigo/server-guardian/INICIO-RAPIDO.md` a partir da inicialização das identidades para cadastrar Agent, broker, transportes e grupo. O roteiro tem configuração explícita: não há senha padrão nem descoberta automática de Agents. O estado privado do operador deve ter modo 0700. Não reutilize identidades de laboratório no seu computador.

## Escolher o modo

Depois de configurar um grupo real conforme o roteiro:

```bash
SGC="$HOME/.local/share/sg-controller/current"
"$SGC/venv/bin/python" "$SGC/src/guardian-executar.py" --state "$HOME/.local/state/sg-campanha-01" iniciar /CAMINHO/grupo.json --modo blocos --bloco kernel-completo
"$SGC/venv/bin/python" "$SGC/src/guardian-executar.py" --state "$HOME/.local/state/sg-campanha-01" preparar
```

Revise o plano e seus impactos. Para execução por controle, use `passo-a-passo`; para a seleção inteira, `completo`. Cada campanha precisa de diretório próprio. Os três modos continuam exigindo aprovação explícita.

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-executar.py" --state "$HOME/.local/state/sg-campanha-01" executar --approve HASH_EXATO_DA_ETAPA
```

Saída 2 e `pendente_reboot` são pendências. Reinicie apenas a VM indicada, pelo acesso administrativo, e execute `verificar`. Quando voltar a `a_preparar`, prepare a próxima etapa. Nunca ignore um estado interrompido ou apague o journal para tentar novamente.

```bash
"$SGC/venv/bin/python" "$SGC/src/guardian-executar.py" --state "$HOME/.local/state/sg-campanha-01" verificar
"$SGC/venv/bin/python" "$SGC/src/guardian-executar.py" --state "$HOME/.local/state/sg-campanha-01" relatorio
```

A recuperação usa os planos e recibos preservados, conforme `hardening/CONTROLES.md`, `hardening/FROTA.md` e `docs/MODOS-DE-EXECUCAO.md`. O rollback também pode exigir reboot. Atualização do programa não equivale a migração ou reversão do banco da sua aplicação.

## Eventos sem interface gráfica

Use o Python do prefixo instalado para executar `guardian-eventos.py --help`. `status`, `alerts`, `events` e `export` oferecem leitura humana ou JSON. `ack` exige operador autenticado, banco de autenticação privado e senha pelo prompt protegido. `timer-install` e `timer-remove` configuram a execução periódica; sensores podem informar fontes parciais ou indisponíveis.

## Conferir evidências offline

Depois da instalação do Controller e da extração do código, na pasta desta entrega:

```bash
"$HOME/.local/share/sg-controller/current/venv/bin/python" verificar-evidencias.py evidencias --project-root codigo/server-guardian --source server-guardian.zip
```

Isso verifica os registros e assinaturas existentes; não reinicia uma VM nem substitui seu teste local. Esta rodada não publica no GitHub. Próximos sistemas da fila: Ubuntu Server e Ubuntu Desktop.
