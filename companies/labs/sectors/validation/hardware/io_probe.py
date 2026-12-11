"""Leitura de um bloco virtual de 4 KiB sem disco de origem."""
import errno
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys

NAME = "guardian-lab-hardware-leitura"


def dm(*args):
    subprocess.run(["/usr/sbin/dmsetup", *args], check=True)


def switch(target):
    dm("suspend", NAME)
    try:
        dm("reload", NAME, "--table", "0 8 " + target)
    finally:
        dm("resume", NAME)


def read():
    try:
        fd = os.open(Path("/dev/mapper", NAME), os.O_RDONLY | os.O_DIRECT)
        try:
            with mmap.mmap(-1, 4096) as block:
                count = os.readv(fd, [block])
                return "zeros" if count == 4096 and block[:] == bytes(4096) else "divergente"
        finally:
            os.close(fd)
    except OSError as error:
        if error.errno == errno.EIO:
            return "EIO"
        raise


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "criar":
        dm("create", NAME, "--table", "0 8 zero")
    elif action == "falhar":
        switch("error")
    elif action == "restaurar":
        switch("zero")
    elif action == "remover":
        dm("remove", NAME)
    elif action == "ler":
        print(json.dumps(read()))
    else:
        raise ValueError(action)
