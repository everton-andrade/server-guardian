"""Small, deterministic handoff state; records evidence, never caches approval."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'intelligence/STATE.json'


def checkout(root=ROOT):
    root=Path(root)
    from holding.registry import source_files
    names=source_files(root)
    selected={}
    for name in sorted(set(names)-{''}):
        path=Path(name)
        if name=='intelligence/STATE.json' or path.parts[0] in ('docs','release','dist'):
            continue
        if path.suffix not in ('.py','.json','.sh','.toml','.ini','.cfg','.yml','.yaml','.service','.timer','.desktop') and name!='AGENTS.md':
            continue
        file=root/path
        if file.is_symlink():value='symlink:'+str(file.readlink())
        else:value=hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else None
        selected[name]=value
    for name in ('release/product.json','release/acceptance-policy.json','release/saas-pilot-policy.json','release/foco-atual.json'):
        path=root/name
        if path.exists():selected[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    fingerprint=hashlib.sha256(json.dumps(selected,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if (root/'.git').exists():
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
        scope='Tracked/untracked non-ignored code, tests and configuration; excludes docs, evidence and generated state'
    else:
        manifest=root/'release-manifest.json'
        if not manifest.is_file():manifest=root.parent/'release.json'
        head='export:'+hashlib.sha256(manifest.read_bytes()).hexdigest()
        scope='Declared export source with current file bytes; excludes docs/evidence/state; not Git history or authenticity proof'
    return dict(head=head,code_fingerprint=fingerprint,files=len(selected),scope=scope)


def test_record(path,current):
    path=Path(path)
    if path.stat().st_size>2_000_000:raise ValueError('Test summary too large')
    data=json.loads(path.read_text())
    if data.get('schema_version')!=1 or 'checkout' not in data:raise ValueError('Summary lacks source fingerprint')
    hashes=data.get('evidence_sha256',{})
    if set(hashes)!={'pytest.log','junit.xml'}:raise ValueError('Missing evidence hashes')
    for name,digest in hashes.items():
        file=path.parent/name
        if not isinstance(digest,str) or hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
            raise ValueError('Changed or missing test evidence')
    from tools.test_runner import junit_counts
    counts,failures=junit_counts(path.parent/'junit.xml')
    if counts!=data['counts']:raise ValueError('Counts disagree with JUnit')
    passed=data['exit_code']==0 and counts['passed']>0 and not counts['failed'] and not counts['errors']
    if (data['status']=='passed')!=passed:raise ValueError('Inconsistent test status')
    return dict(summary=str(path),status=data['status'],counts=counts,
                code_matches=current['code_fingerprint']==data['checkout']['code_fingerprint'],
                selection=data['selection'],scope='Observed local test artifacts, not native/physical acceptance or independent attestation')


def refresh(summaries=(),output=STATE):
    current=checkout();product=json.loads((ROOT/'release/product.json').read_text())
    records=[]
    for path in summaries:
        try:records.append(test_record(path,current))
        except (OSError,ValueError,KeyError):records.append(dict(summary=str(path),status='unavailable_or_changed',code_matches=False))
    data=dict(schema='sg.dev-state.v1',version=product['version'],checkout=current,
              focus=['debian13-cli','debian13-desktop'],order='CLI, complete block validation, then GUI',
              ubuntu='VM images deleted at owner request; code and historical reports retained',
              saas='Systems and SaaS share Platform. Response handles internal incident triage through Platform. Accounts/fleet CLI and local training web UI implemented; approved exercises, private capture and SMTP adapter. Public network deployment, external mail pilot and billing not qualified',
              tests=records,
              next_steps=['Read component context and actual affected files','Run curated tests; unknown impact falls back to full suite','Full regression before packaging; native acceptance only for applicable changes'],
              limitations=['State is a handoff index, not execution authorization','Historical qualification remains bound to its original runtime'])
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');return data


def inspect():
    data=json.loads(STATE.read_text());current=checkout()
    tests=[]
    for record in data.get('tests',[]):
        try:tests.append(test_record(record['summary'],current))
        except (OSError,ValueError,KeyError):tests.append(dict(summary=record.get('summary'),status='unavailable_or_changed',code_matches=False))
    data['tests']=tests
    return dict(data,code_matches=current['code_fingerprint']==data['checkout']['code_fingerprint'],
                notice='If code changed, refresh context and test affected scope; never reuse old approval as a cache')
