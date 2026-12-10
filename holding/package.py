"""Reviewable working-tree snapshots without staging, committing or pushing Git."""
import hashlib
import json
from pathlib import Path
import zipfile
from .registry import source_files,inspect

FORBIDDEN_SUFFIXES={'.qcow2','.vdi','.vmdk','.sqlite3','.eml','.wav'}
FORBIDDEN_NAMES={'private.key','session.token','ACESSO-LOCAL.txt','desktop-user.json','.env','smtp.json'}


def package(root,destination):
    root=Path(root).resolve();destination=Path(destination).absolute()
    if destination.resolve().is_relative_to(root):raise ValueError('Package outside source tree')
    if destination.exists():raise ValueError('Preserve previous package')
    if inspect(root)['status']!='passed':raise ValueError('Holding inventory needs review')
    files={};destination.parent.mkdir(parents=True,exist_ok=True)
    public=json.loads((root/'holding/public-evidence.json').read_text())['files']
    try:
        with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
            for name in source_files(root):
                if name=='release-manifest.json':continue
                path=root/name
                if path.is_symlink() or not path.resolve().is_relative_to(root):raise ValueError('Unsafe source path')
                body=path.read_bytes()
                historical_tone=path.suffix=='.wav' and public.get(name)==hashlib.sha256(body).hexdigest()
                if (path.suffix in FORBIDDEN_SUFFIXES and not historical_tone) or path.name in FORBIDDEN_NAMES:raise ValueError('Private artifact in source; review before packaging')
                if body.lstrip().startswith((b'-----BEGIN OPENSSH PRIVATE KEY-----',b'-----BEGIN PRIVATE KEY-----',b'-----BEGIN RSA PRIVATE KEY-----')):raise ValueError('Private key in source')
                files[name]=hashlib.sha256(body).hexdigest();archive.writestr('server-guardian/'+name,body)
            fingerprint=hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            data=dict(schema_version=1,state_contract='sg00-state-v1',revision='working-tree:'+fingerprint,worktree=True,files=files)
            archive.writestr('server-guardian/release-manifest.json',json.dumps(data,sort_keys=True))
    except BaseException:
        destination.unlink(missing_ok=True);raise
    digest=hashlib.sha256(destination.read_bytes()).hexdigest()
    return dict(status='packaged_uncommitted_source',sha256=digest,source_fingerprint=fingerprint,files=len(files),bytes=destination.stat().st_size,git_mutations=False)
