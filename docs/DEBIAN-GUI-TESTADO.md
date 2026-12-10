# Usar o Server Guardian no Debian 13 com GNOME

**Validação atual: 0.4.0-dev.6.** Consulte [resultados, evidências e limites da rodada de 9–10/12/2026](qualifications/debian-gui-dev6-20261209/RESULTADOS.md). Para o primeiro uso no PC, siga [uma única máquina](TESTE-UMA-MAQUINA.md). Os números históricos no final desta página pertencem à rodada anterior, não são contagens da dev.6.

Esta entrega fecha a etapa Debian GUI: Controller/Agent, painel e CLI, cinco controles mantidos nos três modos, persistência e rollback após reboots, eventos e atualização/reversão do Controller. A bancada é uma imagem oficial Debian cloud com GNOME e kernel genérico, em hardware emulado.

O painel é uma interface web aberta no navegador. A instalação inicial do Agent, as identidades, o SSH e os grupos continuam sendo configurados pelo roteiro `server-guardian/INICIO-RAPIDO.md`; ainda não existe um instalador gráfico que faça esse cadastro sozinho. Os três modos de campanha são comandos de terminal, descritos em `server-guardian/docs/MODOS-DE-EXECUCAO.md`.

## 1. Conferir e instalar

Na pasta externa extraída deste ZIP:

```bash
sha256sum -c SHA256SUMS
unzip server-guardian.zip
cd server-guardian
sudo apt-get update
sudo apt-get install -y python3-venv openssh-client
python3 guardian-install.py --prefix "$HOME/.local/share/sg-controller" install --source "$PWD" --role controller
```

Prepare o Agent, a confiança e a operação seguindo `INICIO-RAPIDO.md`. Controller e Agent podem estar na mesma VM de teste ou em máquinas distintas; cada instância deve ter suas próprias identidades. Nunca copie as chaves privadas da bancada. Não existe senha padrão do produto.

## 2. Abrir o painel de uma operação já cadastrada

Os exemplos abaixo usam a operação criada pelo roteiro inicial. Ajuste `OPERACAO` se escolheu outro diretório. Execute como o usuário do Controller, em sua sessão normal:

```bash
SGC="$HOME/.local/share/sg-controller/current"
OPERACAO="$HOME/.local/state/sg-operacao-01"
ls "$OPERACAO/group.json"
umask 077
```

Se `group.json` não existir, conclua o roteiro inicial antes de iniciar o painel. Na primeira utilização, crie uma conta de leitura. A senha é solicitada sem aparecer no terminal:

```bash
"$SGC/venv/bin/python" "$SGC/src/tools/controller_auth.py" --database "$OPERACAO/auth.sqlite" add-user leitor --role reader
```

Se a conta já existe, mantenha-a; não repita seu cadastro. O perfil `reader` foi usado nos testes gráficos. Para administração, o programa também oferece o perfil `operator`; os controles e confirmações mantêm suas verificações próprias.

Inicie o servidor e mantenha esse terminal aberto:

```bash
"$SGC/venv/bin/python" "$SGC/src/tools/fleet_dashboard.py" \
  "$OPERACAO/group.json" \
  --journal "$OPERACAO/journal.sqlite" \
  --auth-db "$OPERACAO/auth.sqlite" \
  --port 8766
```

Abra `http://127.0.0.1:8766` no navegador dessa VM. Entre com a conta criada. O painel permite consultar máquinas, grupos, relatórios e a central de eventos. A coleta precisa estar ativada no Agent e no Controller, conforme `docs/CENTRAL-DE-EVENTOS.md`; sem ela, o painel deve indicar ausência ou desatualização dos dados.

## 3. Navegador usado na validação

O Epiphany apresentou travamento ao restaurar cinco abas na VM emulada. O mesmo boot, com os mesmos cinco controles ativos, passou com um perfil nativo isolado e sandbox padrão. A estabilidade com múltiplas abas restauradas permanece sem homologação.

Para reproduzir o caminho gráfico aprovado, use um perfil novo exclusivo do painel. Em outro terminal da sessão GNOME, como usuário comum:

```bash
sudo apt-get install -y epiphany-browser
install -d -m 700 "$HOME/.local/share/epiphany"
PERFIL_SG=$(mktemp -d "$HOME/.local/share/epiphany/guardian-qa-XXXXXX")
epiphany-browser --private-instance --profile="$PERFIL_SG" --new-window http://127.0.0.1:8766
```

Isso separa a sessão do painel das abas do navegador habitual. Os dados de auditoria, identidades e rollback permanecem no Controller/Agent; não ficam nesse perfil do navegador. A validação não desativou sandbox, AppArmor ou verificações de autenticação.

## 4. Aplicar e reverter

Use `INICIO-RAPIDO.md` para o primeiro controle e `docs/MODOS-DE-EXECUCAO.md` para escolher `passo-a-passo`, `blocos` ou `completo`. Revise os planos e use a aprovação exata solicitada. Resultado pendente de reboot exige reiniciar e verificar. Guarde o diretório da operação para permitir a recuperação.

Esta entrega foi verificada em uma VM de teste e não mede a compatibilidade com todos os programas de um cliente. Confira o relatório para os limites e resultados concretos. Nenhuma pontuação Lynis nova foi medida.

## Resultado histórico da etapa anterior

- Três modos, cinco controles por modo, 15 reboots de hardening e um reboot com a coleta desativada.
- 231 verificações HTTP/PostgreSQL, 128 recibos do broker e 139 respostas do Agent verificados.
- Atualização B com marcador de build, execução de seu runtime e reversão para A, com preservação exata do estado privado.
- 24 capturas gráficas revisadas; seis capturas de áudio sintético vinculadas a boots distintos. Não houve captura de microfone.

Somente esta etapa foi finalizada. Nenhum envio ao GitHub foi realizado. Debian CLI mínimo novo e os perfis Ubuntu continuam fora deste fechamento.
