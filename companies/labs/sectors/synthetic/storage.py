"""Private, transactional export. Synthetic data stays outside the source tree."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from .schema import FIELDS,REFERENCES,integer
from .validate import validate

ROOT=Path(__file__).resolve().parents[4]


def outside(path):
    path=Path(path).absolute()
    if path.is_symlink() or path.resolve().is_relative_to(ROOT):raise ValueError('Keep generated datasets outside source and Git')
    if path.exists():raise FileExistsError('Choose a new output directory; previous datasets are preserved')
    return path


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n');path.chmod(0o600)


def database(data,path):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA defer_foreign_keys=ON');db.execute('BEGIN')
        for table,rows in data['tables'].items():
            columns=FIELDS[table].split();definitions=[]
            for field in columns:
                kind='INTEGER' if integer(field) else 'TEXT'
                definition=f'"{field}" {kind} NOT NULL'
                if field=='id':definition+=' PRIMARY KEY'
                if field in REFERENCES.get(table,{}):definition+=f' REFERENCES "{REFERENCES[table][field]}"(id)'
                definitions.append(definition)
            db.execute('CREATE TABLE "'+table+'"('+','.join(definitions)+')')
        for table,rows in data['tables'].items():
            columns=FIELDS[table].split();names=','.join('"'+c+'"' for c in columns)
            db.executemany('INSERT INTO "'+table+'"('+names+') VALUES('+','.join('?' for _ in columns)+')',[tuple(row[c] for c in columns) for row in rows])
        if db.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('SQLite foreign key validation failed')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite integrity validation failed')


def export(data,destination):
    report=validate(data)
    if report['status']!='passed':raise ValueError('Dataset invariants failed: '+', '.join(report['errors']))
    destination=outside(destination);destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    stage=Path(tempfile.mkdtemp(prefix='.guardian-dataset-',dir=destination.parent))
    try:
        write(stage/'data.json',data);write(stage/'validation.json',report)
        for table,rows in data['tables'].items():
            path=stage/(table+'.csv')
            with path.open('w',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=FIELDS[table].split());writer.writeheader();writer.writerows(rows)
            path.chmod(0o600)
        database(data,stage/'dataset.sqlite3')
        from .prism import specification
        write(stage/'openapi.json',specification(data))
        files={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(stage.iterdir())}
        manifest=dict(schema='sg.lab.dataset.manifest.v1',synthetic=True,company=data['company'],sector=data['sector'],seed=data['seed'],generator=data['generator'],sqlite_version=sqlite3.sqlite_version,files=files)
        write(stage/'manifest.json',manifest)
        # Do not silently merge with or replace an existing dataset.
        if destination.exists():raise FileExistsError('Output appeared during generation')
        os.rename(stage,destination)
    except BaseException:shutil.rmtree(stage,ignore_errors=True);raise
    return dict(status='generated',company=data['company'],sector=data['sector'],rows=report['rows'],output=str(destination))


def check(directory):
    directory=Path(directory)
    if directory.is_symlink():raise ValueError('Dataset directory must not be a link')
    descriptor=directory/'manifest.json'
    if descriptor.is_symlink() or descriptor.stat().st_size>64000:raise ValueError('Unsafe or oversized manifest')
    manifest=json.loads(descriptor.read_text())
    if manifest.get('schema')!='sg.lab.dataset.manifest.v1' or manifest.get('synthetic') is not True:raise ValueError('Dataset manifest required')
    if not isinstance(manifest.get('files'),dict) or not 4<=len(manifest['files'])<=20 or 'data.json' not in manifest['files']:raise ValueError('Incomplete manifest')
    for name,digest in manifest['files'].items():
        path=directory/name
        if Path(name).name!=name or path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):raise ValueError('Unsafe dataset path')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Dataset file changed: '+name)
    if (directory/'data.json').stat().st_size>64*1024*1024:raise ValueError('Dataset exceeds 64 MiB JSON limit')
    data=json.loads((directory/'data.json').read_text());report=validate(data)
    expected={'data.json','validation.json','dataset.sqlite3','openapi.json'}|{name+'.csv' for name in data['tables']}
    if set(manifest['files'])!=expected or manifest.get('company')!=data['company'] or manifest.get('sector')!=data['sector']:raise ValueError('Manifest differs from dataset contract')
    if report['status']!='passed':raise ValueError('Dataset validation failed')
    return dict(report,integrity='verified_against_local_manifest',authenticity='unsigned_local_synthetic_fixture')
