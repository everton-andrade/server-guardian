"""Prepare, but never boot, a representative VM from an owner-approved clean base."""
import hashlib
import json
from pathlib import Path
import subprocess
import uuid
from companies.labs.profiles import validate_profile


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):result.update(block)
    return result.hexdigest()


def plan(profile,approved_packages=(),approved_services=()):
    checked=validate_profile(profile);profile=checked['profile']
    if profile['os']['id']!='debian' or profile['os']['version']!='13' or profile['os']['architecture'] not in ('amd64','x86_64'):raise ValueError('Only Debian 13 amd64 replicas are implemented')
    if len({p['name'] for p in profile['packages']})!=len(profile['packages']) or len({s['name'] for s in profile['services']})!=len(profile['services']):raise ValueError('Duplicate profile entries')
    if not {p['name'] for p in profile['packages']}<=set(approved_packages):raise ValueError('Explicit operator package approval required')
    if not {s['name'] for s in profile['services']}<=set(approved_services):raise ValueError('Explicit operator service approval required')
    return dict(schema='sg.lab.replica.plan.v1',assurance='representative_only',profile=profile,
                requested_kernel=profile['os']['kernel'],kernel_match='not_verified',booted=False,health='not_verified',
                transfers=['os_version','selected_packages_and_versions','selected_service_states'],
                excludes=['customer_disks','credentials','application_data','production_agent_identity','network_topology'],
                requires='Owner-approved clean cloud image for Debian 13, with SHA256 and cloud-init; package availability and health verified only after guest boot')


def prepare(profile,base,base_sha256,output,*,approved_packages=(),approved_services=(),qemu_img='qemu-img',genisoimage='genisoimage'):
    spec=plan(profile,approved_packages,approved_services)
    base=Path(base).absolute();output=Path(output).absolute()
    if base.is_symlink() or not base.is_file() or not isinstance(base_sha256,str) or len(base_sha256)!=64 or digest(base)!=base_sha256:raise ValueError('Clean base and exact SHA256 required')
    if any(c in str(base) for c in (',','\n','\r')):raise ValueError('Unsupported image path')
    root=Path(__file__).resolve().parents[4]
    if output.resolve().is_relative_to(root):raise ValueError('Keep replica disks outside source')
    info=json.loads(subprocess.check_output([qemu_img,'info','--output=json','-f','qcow2',str(base)],timeout=30))
    if info.get('format')!='qcow2' or info.get('backing-filename') or info.get('encrypted'):raise ValueError('Standalone unencrypted clean qcow2 base required')
    output.mkdir(mode=0o700,parents=True,exist_ok=False)
    identifier='guardian-replica-'+uuid.uuid4().hex
    userdata=dict(hostname=identifier,manage_etc_hosts=True,ssh_deletekeys=True,ssh_genkeytypes=['ed25519'],ssh_pwauth=False,disable_root=True,
                  package_update=True,packages=[[p['name'],p['version']] for p in profile['packages']],
                  runcmd=[['systemctl','start' if s['expected_state']=='active' else 'stop','--',s['name']] for s in profile['services']],
                  final_message='Guardian replica preparation completed; inspect cloud-init result and audit before qualification.')
    (output/'user-data').write_text('#cloud-config\n'+json.dumps(userdata,indent=2)+'\n')
    (output/'meta-data').write_text(json.dumps({'instance-id':identifier,'local-hostname':identifier})+'\n')
    record=dict(spec,instance_id=identifier,base_sha256=base_sha256,base_path=str(base),status='preparing',
                agent_identity='not_enrolled; must enroll separately if used',customer_access='none provisioned',booted=False)
    record_path=output/'replica.json';record_path.write_text(json.dumps(record,indent=2)+'\n')
    try:
        subprocess.run([qemu_img,'create','-f','qcow2','-F','qcow2','-b',str(base),str(output/'disk.qcow2')],check=True,capture_output=True,timeout=30)
        subprocess.run([genisoimage,'-quiet','-output',str(output/'seed.iso'),'-volid','cidata','-joliet','-rock',str(output/'user-data'),str(output/'meta-data')],check=True,capture_output=True,timeout=30)
        if digest(base)!=base_sha256:raise ValueError('Base changed during preparation')
        record.update(status='prepared_not_booted',seed_sha256=digest(output/'seed.iso'))
    except BaseException:
        record['status']='failed_prepare';record_path.write_text(json.dumps(record,indent=2)+'\n');raise
    record_path.write_text(json.dumps(record,indent=2)+'\n');return record
