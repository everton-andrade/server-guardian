"""Private bounded local files; no network transport."""
import json
import os
import stat
from pathlib import Path


def directory(path):
    path=Path(path)
    if path.is_symlink():raise ValueError('Diretório simbólico não permitido')
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    st=path.stat()
    if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:raise ValueError('Use diretório próprio privado (0700)')
    return path


def read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size>1024*1024:raise ValueError('Arquivo regular limitado a 1 MiB')
        return json.load(stream)


def write(path,value):
    path=Path(path);directory(path.parent)
    content=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:stream.write(content)
