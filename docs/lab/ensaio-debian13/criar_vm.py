"""Prepara uma VM nova com a infraestrutura do projeto e imagem de hash fixado."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--projeto", type=Path, required=True)
p.add_argument("--imagem", type=Path, required=True)
p.add_argument("--estado", type=Path, required=True)
p.add_argument("--porta", type=int, default=32415)
args = p.parse_args()
repo = args.projeto.resolve()
root = args.estado.resolve()
if root.exists() or root.is_relative_to(repo):
    p.error("Use uma pasta nova de estado, fora do projeto")
if not (1024 <= args.porta <= 65535):
    p.error("Use uma porta TCP local entre 1024 e 65535")
sys.path.insert(0, str(repo / "lab"))
from fresh_install_acceptance import IMAGES, prepare_vm
os.umask(0o077)
provenance = json.loads(Path(__file__).with_name("imagem-debian.json").read_text())
qemu = shutil.which("qemu-system-x86_64")
qimg = shutil.which("qemu-img")
if not qemu or not qimg or not Path(qemu).with_name("genisoimage").is_file():
    p.error("Instale qemu-system-x86, qemu-utils e genisoimage no host Debian")
arch = subprocess.check_output(["dpkg-architecture", "-qDEB_HOST_MULTIARCH"],text=True).strip()
base = dict(qemu=qemu, qemu_img=qimg, firmware="/usr/share/qemu",library_path="/usr/lib/"+arch)
_, url, sums, algorithm = IMAGES[2]
lab, vm, _ = prepare_vm(base, root, "comparativo-cli", url, sums, algorithm,
                        (args.imagem.resolve(), provenance),args.porta)
vm["memory_mb"] = 1536
lab.config["vms"] = [vm]
(root/"lab.json").write_text(json.dumps(lab.config, indent=2))
lab.up(vm)
