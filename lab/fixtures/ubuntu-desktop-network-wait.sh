#!/bin/sh
# Remove the obsolete cloud-image waiter only on this single-interface desktop fixture.
set -eu
[ "$(hostname -s)" = sg-ubuntu-desktop ]
[ "$(id -un)" = tester ]
systemd-detect-virt --vm >/dev/null
[ "$(sudo netplan get network.renderer)" = NetworkManager ]
[ "$(nmcli -g GENERAL.STATE device show ens3)" = '100 (connected)' ]
[ "$(ls -1 /sys/class/net | sort | paste -sd,)" = ens3,lo ]
networkctl --no-pager status ens3 | grep 'routable (unmanaged)'
systemctl is-enabled NetworkManager-wait-online.service
systemctl is-active NetworkManager
ip route show default | grep 'dev ens3'
if systemctl is-enabled --quiet systemd-networkd-wait-online.service; then
    sudo journalctl -b -u systemd-networkd-wait-online --no-pager | grep -F 'Timeout occurred'
    sudo systemctl disable systemd-networkd-wait-online.service
fi
# Both the remaining network waiter and the route are checked after the next reboot.
