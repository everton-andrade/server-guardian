# Server Guardian · proteção de hardlinks

O pacote inclui o diagnóstico local em `guardian.py` e o broker de propósito único `sg-hardlinks`. O controle aplica `fs.protected_hardlinks=1` em tempo de execução. Esse ajuste restringe a criação de hardlinks para arquivos de outros usuários. Revise a compatibilidade de aplicações que dependem desse comportamento. A configuração persistente do sistema volta a valer após reboot.

## Instalação local

Na raiz do ZIP extraído, use uma conta administrativa em Ubuntu Server ou Debian.

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-cryptography lynis
sudo bash hardening/install.sh
python3 guardian.py
```

O instalador copia código para um diretório versionado em /opt, valida o carregamento e alterna o caminho da versão ativa. O comando fica em /usr/local/bin. Uma atualização preserva o estado em /var/lib/server-guardian-hardlinks e a identidade no diretório do Controller. O provisionamento Vagrant/DNSSEC é independente.

## Primeira inscrição

Execute como usuário normal. Guarde o diretório privado do Controller. A inscrição do servidor fixa a identidade pública autorizada. Em instalações existentes use a identidade e o pin já guardados.

```bash
umask 077
mkdir -p "$HOME/.local/state/server-guardian"
cd "$HOME/.local/state/server-guardian"
sg-hardlinks init controller
sudo /opt/server-guardian-hardlinks/sg-hardlinks enroll "$PWD/controller/identity.json" > servidor.tmp && mv servidor.tmp servidor.json
```

## Medição, alteração e rollback

Gere um ID novo e guarde-o para recuperação. Cada chamada assina uma nova requisição. Repita o mesmo ID de transação para verificar idempotência. A segunda aplicação deve manter o valor em 1.

```bash
TX=$(cat /proc/sys/kernel/random/uuid)
mkdir "$TX"
printf '%s\n' "$TX" > "$TX/id"
sg-hardlinks run status "$TX" --state controller --pin servidor.json
LOGDIR=$(sudo mktemp -d /var/log/server-guardian-lynis.XXXXXXXX)
sudo lynis audit system --quick --no-colors --log-file "$LOGDIR/antes.log" --report-file "$LOGDIR/antes.dat"
sg-hardlinks run apply "$TX" --state controller --pin servidor.json --confirm > "$TX/aplicar.json"
sg-hardlinks verify "$TX/aplicar.json" --controller controller/identity.json --pin servidor.json
sudo lynis audit system --quick --no-colors --log-file "$LOGDIR/depois.log" --report-file "$LOGDIR/depois.dat"
sudo grep -E '^hardening_index=|field:fs.protected_hardlinks;' "$LOGDIR/antes.dat" "$LOGDIR/depois.dat"
```

O recibo contém o valor anterior, o observado após a operação, o ID da transação e o identificador do boot. Se o valor já era 1, o resultado esperado é `compliant`. Mantenha a proteção existente. Um ganho de índice depende da versão, do perfil e da pontuação de partida.

Para desfazer a mudança da sua transação:

```bash
sg-hardlinks run rollback "$TX" --state controller --pin servidor.json --confirm > "$TX/rollback.json"
sg-hardlinks verify "$TX/rollback.json" --controller controller/identity.json --pin servidor.json
```

Após interrupção, execute `status` com o mesmo ID. As fases `preparing` e `restoring` indicam uma operação incompleta. O rollback relê o parâmetro e verifica a restauração antes de finalizar. Se o boot mudou, inspecione o valor atual. O broker recusa restauração de backup de outro boot. A ação privilegiada usa consentimento explícito, assinatura Ed25519, janela temporal e registro de replay; o journal e a chave de recibos ficam sob controle de root. O broker deste controle funciona via entrada padrão, inclusive sobre SSH. A rota de leitura sysctl do SG00 continua com seu contrato original.

## Controller e servidor em computadores diferentes

Instale o pacote nos dois. Crie a identidade no Controller. Transfira **somente** controller/identity.json ao servidor por um canal SSH com chave do host previamente verificada. Ali, um administrador roda `sudo /opt/server-guardian-hardlinks/sg-hardlinks enroll /caminho/identity.json` e devolve o JSON do pin ao Controller pelo canal confiável. Guarde-o como servidor.json.

Use um login SSH dedicado com permissão sudo sem senha somente para `/opt/server-guardian-hardlinks/sg-hardlinks broker`. Por exemplo, para uma conta já criada chamada `sgoperador`, a regra instalada com visudo é:

```text
sgoperador ALL=(root) NOPASSWD: /opt/server-guardian-hardlinks/sg-hardlinks broker
```

Para restringir também a chave de transporte, o campo de opções em authorized_keys pode ser `restrict,command="sudo -n /opt/server-guardian-hardlinks/sg-hardlinks broker"`. O Controller usa autenticação SSH por chave e exige a chave do host já fixada. Execute no Controller:

```bash
sg-hardlinks run status "$TX" --state controller --pin servidor.json --host sgoperador@servidor
sg-hardlinks run apply "$TX" --state controller --pin servidor.json --host sgoperador@servidor --confirm
sg-hardlinks run rollback "$TX" --state controller --pin servidor.json --host sgoperador@servidor --confirm
```

Execute Lynis no servidor avaliado. A assinatura da intenção pertence ao Controller e a do recibo ao broker que efetuou a mudança.
