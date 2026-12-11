import hashlib
import json
import subprocess
import zipfile
from package_release import package


def test_package_uses_committed_bytes_and_excludes_recursive_downloads(tmp_path):
    root=tmp_path/'repo';root.mkdir()
    subprocess.run(['git','init','-q',str(root)],check=True)
    subprocess.run(['git','-C',str(root),'config','user.name','Test'],check=True)
    subprocess.run(['git','-C',str(root),'config','user.email','test@example.invalid'],check=True)
    (root/'guardian.py').write_text('original')
    (root/'guardian.py').chmod(0o755)
    (root/'release/downloads').mkdir(parents=True)
    (root/'release/downloads/old.zip').write_bytes(b'not part of installer')
    (root/'release-manifest.json').write_text('old generated manifest')
    subprocess.run(['git','-C',str(root),'add','.'],check=True)
    subprocess.run(['git','-C',str(root),'commit','-qm','fixture'],check=True)
    (root/'guardian.py').write_text('uncommitted')
    result=package(root,tmp_path/'dist/code.zip')
    with zipfile.ZipFile(tmp_path/'dist/code.zip') as z:
        assert z.read('server-guardian/guardian.py')==b'original'
        assert z.getinfo('server-guardian/guardian.py').external_attr >> 16 & 0o111 == 0o111
        assert not any('/downloads/' in name for name in z.namelist())
        assert z.namelist().count('server-guardian/release-manifest.json')==1
        m=json.loads(z.read('server-guardian/release-manifest.json'))
        assert m['files']=={'guardian.py':hashlib.sha256(b'original').hexdigest()}
    assert result['files']==1
