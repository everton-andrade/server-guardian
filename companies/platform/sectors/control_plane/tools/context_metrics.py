"""Measure artifact bytes and optional offline-tokenizer tokens, never API billing."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
URL='https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken'
VOCAB_SHA='446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d'


def encoder(download=False):
    try:import tiktoken
    except ImportError:return None,'tiktoken is not installed'
    if any(os.environ.get(key) == '' for key in ('TIKTOKEN_CACHE_DIR','DATA_GYM_CACHE_DIR')):
        return None,'Tokenizer cache explicitly disabled; no automatic network access'
    directory=Path(os.environ.get('TIKTOKEN_CACHE_DIR') or os.environ.get('DATA_GYM_CACHE_DIR') or str(Path(tempfile.gettempdir())/'data-gym-cache'))
    file=directory/hashlib.sha1(URL.encode()).hexdigest()
    if download and not file.exists():
        try:
            with urllib.request.urlopen(URL,timeout=10) as response:data=response.read(10_000_001)
            if len(data)>10_000_000 or hashlib.sha256(data).hexdigest()!=VOCAB_SHA:raise ValueError('Invalid tokenizer vocabulary')
            directory.mkdir(mode=0o700,parents=True,exist_ok=True)
            temporary=file.with_suffix('.tmp');temporary.write_bytes(data);temporary.replace(file)
        except (OSError,ValueError) as exc:return None,'Tokenizer download unavailable: '+type(exc).__name__
    if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=VOCAB_SHA:
        return None,'Validated tokenizer vocabulary is not cached; no automatic network access'
    try:return tiktoken.get_encoding('o200k_base'),None
    except Exception as exc:return None,'Tokenizer unavailable: '+type(exc).__name__


def size(text,encoding):
    return dict(utf8_bytes=len(text.encode()),tokens=len(encoding.encode(text,disallowed_special=())) if encoding else None)


def measure(component='saas-cli',summaries=(),download=False):
    from tools.project_intelligence import context,read
    from tools.dev_state import checkout
    encoding,reason=encoder(download)
    compact=context(component);selected=context(component,True)
    import subprocess
    paths=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','*.py'],cwd=ROOT).decode().split('\0')
    baseline='\n'.join('# '+p+'\n'+read(p) for p in sorted(set(paths)) if p and (ROOT/p).is_file())
    contexts={name:size(body,encoding) for name,body in {
        'all_tracked_python_reference':baseline,
        'selected_component_with_source':json.dumps(selected,ensure_ascii=False,separators=(',',':')),
        'component_index_only':json.dumps(compact,ensure_ascii=False,separators=(',',':')),
    }.items()}
    runs=[];fingerprints=set()
    for path in summaries:
        path=Path(path);raw=path.read_bytes()
        if len(raw)>2_000_000:raise ValueError('Summary too large')
        record=json.loads(raw);fingerprints.add((record['checkout']['code_fingerprint'],record.get('environment',{}).get('python'),record.get('environment',{}).get('interpreter')))
        log=path.parent/'pytest.log'
        if log.stat().st_size>50_000_000:raise ValueError('Log too large')
        from tools.dev_state import test_record
        test_record(path,checkout())
        from tools.test_runner import compact_summary
        console=json.dumps(compact_summary(record,path.parent),ensure_ascii=False,separators=(',',':'))+'\n'
        runs.append(dict(summary=str(path),selection=record['selection'],counts=record['counts'],status=record['status'],
                         full_log=size(log.read_text(errors='replace'),encoding),console_summary=size(console,encoding),detailed_summary_file=size(raw.decode(),encoding)))
    return dict(schema='sg.context-metrics.v1',encoding='o200k_base' if encoding else None,tokenizer_unavailable_reason=reason,
                context=contexts,test_runs=runs,comparable_test_checkout=len(fingerprints)==1 if runs else None,
                billing_usage_measured=False,quality_limit='Passing selected and full tests does not prove equivalent coverage for arbitrary defects',
                scope='Artifact size comparison only; index is not source and Python baseline includes unrelated files. Does not measure conversation, hidden context, retries or end-to-end task cost.')
