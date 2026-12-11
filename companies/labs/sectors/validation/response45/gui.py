"""Inventário de autostart XDG em sessão gráfica. Entrada oculta e inerte em pasta privada."""

import configparser
import json
import os
import subprocess
import tempfile
from pathlib import Path


def inspect():
    env = dict(os.environ, DISPLAY=":0", XAUTHORITY=str(Path.home() / ".Xauthority"))
    session = subprocess.run(
        ["pgrep", "-u", str(os.getuid()), "-x", "xfce4-session"], capture_output=True
    )
    display = subprocess.run(["xdpyinfo"], env=env, capture_output=True)
    if session.returncode or display.returncode:
        raise RuntimeError("Sessão XFCE/X11 de laboratório indisponível")
    with tempfile.TemporaryDirectory() as directory:
        auto = Path(directory) / "autostart"
        auto.mkdir()
        before = set(auto.glob("*.desktop"))
        marker = auto / "guardian-lab.desktop"
        marker.write_text(
            "[Desktop Entry]\nType=Application\nName=Guardian Lab\nHidden=true\nExec=/usr/bin/true\n"
        )
        key = configparser.ConfigParser(interpolation=None)
        key.read(marker)
        found = set(auto.glob("*.desktop")) - before
        if found != {marker} or not key.getboolean("Desktop Entry", "Hidden"):
            raise RuntimeError("Entrada do exercício divergente")
        return dict(
            sessao="XFCE/X11",
            display_ativo=True,
            itens_xdg_sistema=len(list(Path("/etc/xdg/autostart").glob("*.desktop"))),
            item_sintetico_identificado=True,
            inicializacao_real_do_item=False,
            operacao="leitura de inventário pelo Labs",
        )


if __name__ == "__main__":
    print(json.dumps(inspect(), ensure_ascii=False))
