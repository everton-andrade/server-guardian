#!/bin/bash
set -euo pipefail
cd /opt/sg-net
ip netns add sg-net
ip link add sg-lab type veth peer name peer0 netns sg-net
ip addr add 192.0.2.1/28 dev sg-lab
ip -6 addr add 2001:db8:45::1/64 dev sg-lab nodad
ip link set sg-lab up
ip -n sg-net link set lo up
ip -n sg-net link set peer0 up
for end in 2 3 4; do
 ip -n sg-net addr add 192.0.2.$end/28 dev peer0
 ip -n sg-net -6 addr add 2001:db8:45::$end/64 dev peer0 nodad
done
for ip in 192.0.2.2 192.0.2.3 192.0.2.4 2001:db8:45::2 2001:db8:45::3; do
 ip netns exec sg-net python3 servidor.py "$ip" 443 "log-$ip" --certificate certificados/server.pem --key certificados/server.key &
done
ip netns exec sg-net python3 servidor.py 192.0.2.2 80 log-http &
python3 servidor.py 192.0.2.1 18088 log-entrada4 &
python3 servidor.py 2001:db8:45::1 18088 log-entrada6 &
ip netns exec sg-net named -g -n 1 -c /etc/bind/sg-net.conf >/var/log/sg-net-dns.log 2>&1 &
resolvectl dns sg-lab 192.0.2.2
resolvectl domain sg-lab '~guardian-net.test'
resolvectl default-route sg-lab no
if test -f /opt/sg-net/validar-dnssec; then resolvectl dnssec sg-lab yes; fi
