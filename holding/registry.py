"""Business units, complete source ownership and explicit legacy capsules."""
import hashlib
import json
from pathlib import Path
import subprocess
from .layout import ROOT,COMPANIES,layout

ROOT_FILES={'README.md','AGENTS.md','INICIO-RAPIDO.md','TESTAR.md','PILOTO.md','SG03_SYSCTL_READ_V1_CONTRACT.md','pyproject.toml','.gitignore','_guardian_compat.py','guardian-security.sh','Iniciar Guardian.desktop','guardian-iniciar.sh'}


def source_files(root=ROOT):
    root=Path(root)
    if (root/'.git').exists():
        names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=root).decode().split('\0')
    elif (root/'release-manifest.json').is_file():
        names=json.loads((root/'release-manifest.json').read_text())['files']
    elif root.name=='src' and (root.parent/'release.json').is_file():
        # The existing installer stores the manifest beside src, not inside it.
        names=json.loads((root.parent/'release.json').read_text())['manifest']['files']
    else:raise ValueError('Source inventory requires a checkout or release manifest')
    for name in names:
        if name and (Path(name).is_absolute() or '..' in Path(name).parts):raise ValueError('Unsafe manifest path')
    return sorted(name for name in set(names) if name and (root/name).is_file() and not name.startswith(('release/artifacts/','release/downloads/','dist/')))


def owner(path,root=ROOT):
    name=Path(path).as_posix();parts=Path(name).parts
    if not parts or Path(name).is_absolute() or '..' in parts:raise ValueError('Unsafe ownership path')
    if parts[0]=='companies':
        if len(parts)>1 and parts[1] in COMPANIES:return parts[1]
        if name=='companies/__init__.py':return 'platform'
        raise ValueError('Unknown company directory')
    mapping=layout(Path(root).resolve())
    if name in mapping['owners']:return mapping['owners'][name]['company']
    if name.startswith('modules/module_08/'):return 'commerce'
    if name.startswith(('modules/module_02/','modules/module_07/','docs/qualifications/','hardening/evidencias/','hardening/testes-frota/')):return 'audit'
    if name.startswith(('lab/','docs/lab/')) or name in ('Vagrantfile','lab.sh'):return 'labs'
    if name.startswith('tests/pentest/'):return 'pentest'
    if name.startswith('tests/response/'):return 'response'
    if name.startswith('tests/saas/'):return 'platform'
    if name.startswith(('tests/','.github/')):return 'audit'
    if parts[0] in ('holding','tools','modules','controls','blocks','hardening','platforms','provisioning','sg-module00-controller-agent-v0.1','intelligence','release','docs'):return 'platform'
    if name in ROOT_FILES or (len(parts)==1 and name.startswith('guardian') and name.endswith('.py')):return 'platform'
    raise ValueError('Unassigned file: '+name)


def company(identifier,root=ROOT):
    if identifier not in COMPANIES:raise ValueError('Unknown company')
    data=json.loads((Path(root)/'companies'/identifier/'company.json').read_text())
    if data.get('id')!=identifier or data.get('schema')!='sg.company.v1':raise ValueError('Invalid company manifest')
    return data


def inspect(root=ROOT):
    root=Path(root);files=source_files(root);counts={name:0 for name in COMPANIES};unassigned=[]
    for name in files:
        try:counts[owner(name,root)]+=1
        except ValueError:unassigned.append(name)
    sealed=json.loads((root/'holding/sealed-capsules.json').read_text())['files']
    changed=[name for name,digest in sealed.items() if not (root/name).is_file() or hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest]
    redirects=layout(root.resolve())['redirects'];missing=[]
    for old,target in redirects.items():
        if not (root/old).is_file() or not (root/target).is_file():missing.append(old)
    from .boundaries import check
    boundaries=check(root)
    return dict(schema='sg.holding.inventory.v1',companies=[dict(company(root=root,identifier=name),source_files=counts[name]) for name in COMPANIES],
                redirected_implementations=len(redirects),sealed_files=len(sealed),changed_sealed_files=changed,missing_implementations=missing,unassigned_files=unassigned,
                boundaries=boundaries,status='passed' if not (changed or missing or unassigned) and boundaries['status']=='passed' else 'needs_review',scope='Source organization and compatibility checks; not independent native qualification or proof that planned sectors are implemented.')
