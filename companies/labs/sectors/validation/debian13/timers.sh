#!/bin/bash
set -eu
# Apenas na VM descartável após os scripts transacionais de arquivos.
d=/var/lib/guardian-labs-campanha
test -s "$d/etapas.json"
test -f /etc/systemd/system/guardian-fixture.service
if [ -x /usr/bin/aide ] && [ -f /etc/aide/sg-aide.conf ]; then
 if [ ! -e /var/lib/aide ]; then install -d -m0700 /var/lib/aide; fi
 if [ ! -e /var/lib/aide/sg.db.gz ] && [ ! -e /var/lib/aide/sg.db.new.gz ] && /usr/bin/aide --config=/etc/aide/sg-aide.conf --config-check && timeout 300 /usr/bin/aide --config=/etc/aide/sg-aide.conf --init > "$d/aide-init.log" 2>&1; then
  mv /var/lib/aide/sg.db.new.gz /var/lib/aide/sg.db.gz
  systemctl enable --now sg-aide-check.timer
  echo "AIDE inicializado e timer ativo"
 else echo "ALERTA: baseline AIDE pendente"; fi
fi
if [ -x /usr/bin/rkhunter ] && [ -f /etc/systemd/system/sg-rkhunter-check.timer ]; then
 if /usr/bin/rkhunter --config-check > "$d/rkhunter-config.log" 2>&1; then
  systemctl enable --now sg-rkhunter-check.timer
  echo 'Timer rkhunter ativo'
 else echo 'ALERTA: configuração rkhunter pendente'; fi
fi
if [ -x /usr/bin/aide ]; then
 canary="$d/aide-fixture"
 mkdir -m0700 "$canary"
 printf 'registro sintetico 1\n' > "$canary/canario"
 printf 'database_in=file:%s/aide.db\ndatabase_out=file:%s/aide.db\n%s/canario$ p+s+sha256\n' "$d" "$d" "$canary" > "$d/canario.conf"
 if /usr/bin/aide --config="$d/canario.conf" --init > "$d/canario-init.log" 2>&1 && /usr/bin/aide --config="$d/canario.conf" --check > "$d/canario-inicial.log" 2>&1; then
  printf 'registro sintetico 2\n' > "$canary/canario"
  rc=0
  /usr/bin/aide --config="$d/canario.conf" --check > "$d/canario-mudanca.log" 2>&1 || rc=$?
  echo "AIDE canário: verificação inicial 0, alteração $rc (esperado 4)"
  printf 'registro sintetico 1\n' > "$canary/canario"
  /usr/bin/aide --config="$d/canario.conf" --check > "$d/canario-final.log" 2>&1 && echo "AIDE canário restaurado"
 else echo "ALERTA: canário AIDE inconclusivo"; fi
fi
