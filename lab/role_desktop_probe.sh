#!/bin/sh
# Run inside a disposable graphical VM as its test user.
set -eu
runtime=/run/user/$(id -u)
export XDG_RUNTIME_DIR="$runtime" DBUS_SESSION_BUS_ADDRESS="unix:path=$runtime/bus"
if pid=$(pgrep -u "$(id -u)" -x gnome-shell | head -1) && [ -n "$pid" ]; then
    session=gnome
    export DISPLAY=$(tr '\0' '\n' <"/proc/$pid/environ" | sed -n 's/^DISPLAY=//p')
    export XAUTHORITY=$(tr '\0' '\n' <"/proc/$pid/environ" | sed -n 's/^XAUTHORITY=//p')
    browser=epiphany
else
    session=xfce
    pgrep -u "$(id -u)" -x xfce4-session >/dev/null
    export DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority"
    browser=netsurf-gtk
fi
systemctl is-active display-manager
xdpyinfo >/dev/null
mkdir -p "$HOME/sg-role"
title="Guardian-$(date +%s)"
page="$HOME/sg-role/browser.html"
printf '<title>%s</title><h1>Server Guardian</h1>\n' "$title" > "$page"
nohup "$browser" "file://$page" >"$HOME/sg-role/browser.log" 2>&1 </dev/null &
i=0
until xwininfo -root -tree | grep -F "$title" >/dev/null; do
    i=$((i+1))
    [ "$i" -lt 100 ] || exit 2
    sleep 2
done
printf '%s: sessão, arquivo de teste e navegador verificados\n' "$session"
if [ "$session" = gnome ]; then
    gdbus call --session --dest org.freedesktop.secrets --object-path /org/freedesktop/secrets \
        --method org.freedesktop.Secret.Service.ReadAlias default
fi
