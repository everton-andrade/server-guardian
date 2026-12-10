"""Load one authoritative implementation with the legacy import/path contract.

__file__ intentionally remains the regular compatibility file so existing resource
paths and isolated installers keep their semantics. Tracebacks/function inspection
point to the authoritative company source via compile's filename.
"""
from pathlib import Path
from importlib.machinery import SourceFileLoader
from .layout import implementation


def load(namespace):
    legacy=Path(namespace['__file__']).absolute()
    root=next((p for p in legacy.parents if (p/'holding/legacy-map.json').is_file()),None)
    if root is None:raise ImportError('Server Guardian implementation map unavailable')
    target=implementation(legacy,root)
    if target==legacy or not target.is_file():raise ImportError('Company implementation unavailable')
    code=SourceFileLoader(namespace['__name__'],str(target)).get_code(namespace['__name__'])
    exec(code,namespace)
