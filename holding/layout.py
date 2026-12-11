"""Explicit implementation map; legacy paths remain stable public entry points."""
from functools import lru_cache
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COMPANIES=('platform','labs','audit','commerce','response','pentest')


@lru_cache(maxsize=8)
def layout(root=ROOT):
    root=Path(root).resolve()
    data=json.loads((root/'holding/legacy-map.json').read_text())
    if data.get('schema')!='sg.holding.layout.v1':raise ValueError('Unsupported holding layout')
    for old,target in data['redirects'].items():
        for name in (old,target):
            if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe implementation path')
        if target.split('/')[:2] not in [['companies',company] for company in COMPANIES]:raise ValueError('Unknown company')
    return data


def implementation(path,root=ROOT):
    root=Path(root).resolve();path=Path(path)
    name=path.resolve().relative_to(root).as_posix() if path.is_absolute() else path.as_posix()
    target=root/layout(root)['redirects'].get(name,name)
    if target.is_symlink() or not target.resolve().is_relative_to(root):raise ValueError('Unsafe implementation source')
    return target


def logical_path(path,root=ROOT):
    root=Path(root).resolve();path=Path(path)
    name=path.resolve().relative_to(root).as_posix() if path.is_absolute() else path.as_posix()
    reverse={value:key for key,value in layout(root)['redirects'].items()}
    return reverse.get(name,name)
