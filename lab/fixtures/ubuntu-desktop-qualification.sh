#!/bin/sh
# Bootstrap a disposable, SSH-accessible Ubuntu cloud guest for the desktop tests.
set -eu
. /etc/os-release
[ "$ID:$VERSION_ID" = ubuntu:24.04 ]
[ "$(id -un)" = tester ]
[ "$(hostname -s)" = sg-ubuntu-desktop ]
systemd-detect-virt --vm >/dev/null
sudo apt-get update --error-on=any
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ubuntu-desktop-minimal epiphany-browser x11-utils dbus-x11 gnome-keyring \
    libpam-gnome-keyring libgl1-mesa-dri python3-dbus xauth network-manager
# This account is exclusive to the disposable VM.
sudo python3 -c 'import secrets, subprocess; subprocess.run(["chpasswd"],input=("tester:"+secrets.token_hex(20)+"\n").encode(),check=True)'
sudo python3 - <<'PY'
from pathlib import Path
import configparser
path = Path("/etc/gdm3/custom.conf")
settings = configparser.ConfigParser()
settings.optionxform = str
with path.open() as source:
    settings.read_file(source)
settings["daemon"].update(AutomaticLoginEnable="true", AutomaticLogin="tester", WaylandEnable="false")
with path.open("w") as destination:
    settings.write(destination, space_around_delimiters=False)
PY
sudo systemctl set-default graphical.target
sudo systemctl restart gdm3
