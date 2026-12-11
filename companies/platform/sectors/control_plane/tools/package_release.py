"""Package an immutable Git revision without recursively bundling old downloads."""
import hashlib
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path

EXCLUDED = ('release/artifacts/', 'release/downloads/')


def package(root, destination, revision='HEAD'):
    revision = subprocess.check_output(['git','rev-parse','--verify',revision+'^{commit}'],cwd=root,text=True).strip()
    destination.parent.mkdir(parents=True,exist_ok=True)
    command = subprocess.Popen(['git','archive','--format=tar',revision],cwd=root,stdout=subprocess.PIPE)
    files = {}
    try:
        with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
            with tarfile.open(fileobj=command.stdout,mode='r|') as source:
                for member in source:
                    if not member.isfile() or member.name.startswith(EXCLUDED) or member.name=='release-manifest.json': continue
                    body = source.extractfile(member).read()
                    files[member.name] = hashlib.sha256(body).hexdigest()
                    entry = zipfile.ZipInfo('server-guardian/'+member.name)
                    entry.create_system = 3
                    entry.external_attr = (0o100000 | (member.mode & 0o777)) << 16
                    archive.writestr(entry,body,compress_type=zipfile.ZIP_DEFLATED)
            if command.wait(): raise ValueError('Git archive failed')
            data = dict(schema_version=1,state_contract='sg00-state-v1',revision=revision,files=files)
            archive.writestr('server-guardian/release-manifest.json',json.dumps(data,sort_keys=True))
    except BaseException:
        command.kill();command.wait();destination.unlink(missing_ok=True);raise
    finally:
        command.stdout.close()
    digest=hashlib.sha256(destination.read_bytes()).hexdigest()
    (destination.parent/'SHA256SUMS').write_text(digest+'  '+destination.name+'\n')
    return dict(revision=revision,sha256=digest,files=len(files),bytes=destination.stat().st_size)


def main():
    root=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip())
    print(json.dumps(package(root,root/'dist/server-guardian.zip'),indent=2))


if __name__=='__main__': main()
