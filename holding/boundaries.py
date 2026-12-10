"""Explicit library-port imports between companies, with no implicit new privileges."""
import ast
import importlib.util
import json
from pathlib import Path
from .layout import ROOT,layout
from .registry import owner


def _module_path(module,root):
    prefix=module.replace('.','/')
    paths=[prefix+'.py',prefix+'/__init__.py','tools/'+prefix+'.py','sg-module00-controller-agent-v0.1/'+prefix+'.py','sg-module00-controller-agent-v0.1/'+prefix+'/__init__.py']
    return next((path for path in paths if (root/path).is_file()),None)


def imports(root=ROOT):
    root=Path(root);mapping=layout(root.resolve())['redirects'];sources={old:root/new for old,new in mapping.items()}
    mapped=set(mapping.values())
    for path in (root/'companies').rglob('*.py'):
        if '__pycache__' not in path.parts and str(path.relative_to(root)) not in mapped:sources[str(path.relative_to(root))]=path
    result=set()
    for logical,source in sources.items():
        consumer=owner(logical,root);parts=Path(logical).with_suffix('').parts
        package='.'.join(parts[:-1])
        for node in ast.walk(ast.parse(source.read_bytes())):
            if isinstance(node,ast.Import):entries=[(alias.name,'*') for alias in node.names]
            elif isinstance(node,ast.ImportFrom):
                module=node.module or ''
                if node.level:
                    try:module=importlib.util.resolve_name('.'*node.level+module,package)
                    except (ImportError,ValueError):continue
                entries=[(module,alias.name) for alias in node.names]
            else:continue
            for module,symbol in entries:
                target=_module_path(module,root)
                if target is None:continue
                provider=owner(target,root)
                if consumer!=provider:result.add((consumer,provider,module,symbol))
    return [dict(consumer=a,provider=b,module=c,symbol=d) for a,b,c,d in sorted(result)]


def check(root=ROOT):
    expected=json.loads((Path(root)/'holding/library-ports.json').read_text())['ports']
    current=imports(root)
    def key(item):return tuple(item[name] for name in ('consumer','provider','module','symbol'))
    allowed={key(item) for item in expected}
    unexpected=[item for item in current if key(item) not in allowed]
    private=[item for item in current if item['module'].startswith('companies.'+item['provider']+'.sectors.')]
    return dict(status='passed' if not (unexpected or private) else 'needs_review',declared_ports=len(expected),observed_ports=len(current),undeclared_ports=unexpected,private_cross_company_imports=private,
                scope='Library import contracts, not OS isolation. Existing cryptographic and privileged authorization remains authoritative.')
