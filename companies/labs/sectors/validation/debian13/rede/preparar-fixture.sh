#!/bin/bash
# Executar somente no clone descartável da bancada Debian 13.
set -euo pipefail
systemd-detect-virt --vm --quiet
test -f /etc/systemd/system/guardian-fixture.service
cd /opt/sg-net
umask 077
mkdir certificados
cd certificados
for ca in aprovada outra; do
 openssl req -x509 -newkey rsa:2048 -nodes -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" -days 2 -subj "/CN=Labs $ca" -keyout "$ca.key" -out "$ca.pem" 2>/dev/null
done
openssl req -new -newkey rsa:2048 -nodes -subj /CN=fixture -keyout server.key -out server.req 2>/dev/null
echo 'subjectAltName=IP:192.0.2.2,IP:192.0.2.3,IP:2001:db8:45::2,IP:2001:db8:45::3' > ext
openssl x509 -req -days 2 -in server.req -CA aprovada.pem -CAkey aprovada.key -CAcreateserial -extfile ext -out server.pem
cd /var/cache/bind
mkdir sg-net
cd sg-net
chmod 755 .
cat > zone <<'ZONE'
$ORIGIN guardian-net.test.
$TTL 60
@ IN SOA ns hostmaster 1 300 60 3600 60
@ IN NS ns
ns IN A 192.0.2.2
valid IN A 192.0.2.2
invalid IN A 192.0.2.2
ZONE
key=$(dnssec-keygen -q -f KSK -a ECDSAP256SHA256 -n ZONE guardian-net.test)
cat "$key.key" >> zone
dnssec-signzone -n 1 -z -o guardian-net.test -f zone.signed zone "$key" >/dev/null
# Um RR da zona sintética diverge de sua assinatura. A zona válida permanece idêntica.
sed -i '/^invalid\.guardian-net\.test\./s/192\.0\.2\.2/192.0.2.3/' zone.signed
grep -A1 '^invalid\.guardian-net\.test\.' zone.signed |grep -q '192.0.2.3'
install -d /etc/dnssec-trust-anchors.d
dnssec-dsfromkey -2 "$key.key" > /etc/dnssec-trust-anchors.d/sg-net.positive
chmod 644 /etc/dnssec-trust-anchors.d/sg-net.positive zone.signed
cat > /etc/bind/sg-net.conf <<'EOF'
options { directory "/var/cache/bind/sg-net"; listen-on { 192.0.2.2; }; listen-on-v6 { none; }; recursion no; dnssec-validation no; pid-file none; session-keyfile none; };
controls {};
zone "guardian-net.test" { type primary; file "zone.signed"; };
EOF
chmod 644 /etc/bind/sg-net.conf
systemctl restart systemd-resolved
cd /opt/sg-net
cat > /etc/systemd/system/sg-net-fixture.service <<'EOF'
[Unit]
Description=Bancada isolada de rede Guardian
After=network-online.target systemd-resolved.service nftables.service
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash /opt/sg-net/topologia.sh
ExecStop=/usr/sbin/ip netns del sg-net
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now sg-net-fixture.service
