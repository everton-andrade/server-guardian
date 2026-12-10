import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path('/workspace/work/publish-ubuntu-20261203');sys.path.insert(0,str(ROOT))
from companies.labs import prepare_replica
out=Path('/workspace/work/commerce-replicas-20261210')
qemu='/workspace/work/vm/root/usr/bin/qemu-img';iso='/workspace/work/vm/root/usr/bin/genisoimage'
with tempfile.TemporaryDirectory(prefix='replica-format-',dir=out) as t:
    root=Path(t);base=root/'base.qcow2'
    subprocess.run([qemu,'create','-f','qcow2',str(base),'32M'],check=True,capture_output=True)
    before=hashlib.sha256(base.read_bytes()).hexdigest()
    profile=dict(schema='sg.lab.profile.v1',os=dict(id='debian',version='13',architecture='amd64',kernel='6.12.1'),role='application',packages=[],services=[])
    record=prepare_replica(profile,base,before,root/'replica',qemu_img=qemu,genisoimage=iso)
    info=json.loads(subprocess.check_output([qemu,'info','--output=json','-f','qcow2',str(root/'replica/disk.qcow2')]))
    assert info['backing-filename']==str(base) and info['format']=='qcow2'
    assert hashlib.sha256(base.read_bytes()).hexdigest()==before and record['booted'] is False
    subprocess.run([qemu,'check','-f','qcow2',str(root/'replica/disk.qcow2')],check=True,capture_output=True)
    data=(root/'replica/user-data').read_text();assert 'instance-id' in (root/'replica/meta-data').read_text() and 'ssh_pwauth' in data
    with (root/'replica/seed.iso').open('rb') as f:f.seek(32769);assert f.read(5)==b'CD001'
report=dict(schema='sg.lab.replica.disk.acceptance.v1',status='passed',checks=['real_qcow2_overlay','real_iso9660_cloudinit_seed','qemu_image_check','base_byte_preservation','fresh_instance_id','no_vm_boot'],scope='Real qemu-img and genisoimage using an empty 32 MiB format fixture. No OS, cloud-init execution, package installation, networking, application compatibility, reboot or client clone qualification.')
(out/'replica-disk.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
