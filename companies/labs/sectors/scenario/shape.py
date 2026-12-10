"""Metadata-only normalization and bounded synthetic SQLite structure fixtures."""
import hashlib
import json
from pathlib import Path
import sqlite3
from .collect import affinity


def shape(source,anonymous=True):
    tables=source['tables'];names={t['name']:('table_'+str(i+1).zfill(3) if anonymous else t['name']) for i,t in enumerate(tables)}
    fields={t['name']:{c['name']:('field_'+str(i+1).zfill(3) if anonymous else c['name']) for i,c in enumerate(t['columns'])} for t in tables}
    byname={t['name']:t for t in tables};result=[];unresolved=0
    for table in tables:
        cols=[dict(c,name=fields[table['name']][c['name']]) for c in table['columns']];relations=[]
        for relation in table['foreign_keys']:
            target=relation['target'];column=relation['target_column']
            if target in byname and column is None:
                pk=sorted((c for c in byname[target]['columns'] if c['pk']),key=lambda c:c['pk'])
                column=pk[relation['position']]['name'] if relation['position']<len(pk) else None
            if target not in names or column not in fields.get(target,{}) or relation['column'] not in fields[table['name']]:unresolved+=1;continue
            relations.append(dict(group=relation['group'],position=relation['position'],column=fields[table['name']][relation['column']],target=names[target],target_column=fields[target][column]))
        result.append(dict(name=names[table['name']],columns=cols,foreign_keys=relations))
    return dict(schema='sg.lab.shape.v1',tables=result,unresolved_references=unresolved,
                coverage='types_primary_and_selected_foreign_keys; original CHECK/defaults/triggers/unique/application behavior not reproduced')


def identifier(name):return '"'+name.replace('"','""')+'"'


def generate_shape(source,path,records,seed):
    spec=shape(source,anonymous=False)
    if spec['unresolved_references']:raise ValueError('Inclua as tabelas referenciadas antes de gerar a estrutura')
    if records>1000:raise ValueError('Estrutura personalizada limitada a 1000 linhas por tabela')
    tables=spec['tables'];groups={};types={}
    for t in tables:
        for c in t['columns']:
            key=(t['name'],c['name']);groups[key]=key;types[key]=c['type']
    def find(key):
        while groups[key]!=key:groups[key]=groups[groups[key]];key=groups[key]
        return key
    for t in tables:
        for relation in t['foreign_keys']:
            a=(t['name'],relation['column']);b=(relation['target'],relation['target_column'])
            if types[a]!=types[b]:raise ValueError('Relação com tipos distintos exige mapeamento manual')
            groups[find(a)]=find(b)
    values={}
    for key,kind in types.items():
        group=find(key);prefix=hashlib.sha256((str(seed)+repr(group)).encode()).hexdigest()[:12]
        if kind in ('INTEGER','NUMERIC'):items=list(range(1,records+1))
        elif kind=='REAL':items=[float(i+1) for i in range(records)]
        elif kind=='BLOB':items=[('LAB-'+prefix+'-'+str(i)).encode() for i in range(records)]
        else:items=['SIMULADO-'+prefix+'-'+str(i) for i in range(records)]
        values[key]=items
    path=Path(path)
    if path.exists():raise FileExistsError('Preserve o banco de teste anterior')
    try:
        with sqlite3.connect(path) as db:
            db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA defer_foreign_keys=ON');db.execute('BEGIN')
            for t in tables:
                declarations=[identifier(c['name'])+' '+c['type']+(' NOT NULL' if not c['nullable'] or c['pk'] else '') for c in t['columns']]
                pk=sorted((c for c in t['columns'] if c['pk']),key=lambda c:c['pk'])
                if pk:declarations.append('PRIMARY KEY('+','.join(identifier(c['name']) for c in pk)+')')
                db.execute('CREATE TABLE '+identifier(t['name'])+'('+','.join(declarations)+')')
            # Parent uniqueness for selected foreign keys is explicit in the fixture.
            for t in tables:
                group={}
                for relation in t['foreign_keys']:group.setdefault(relation['group'],[]).append(relation)
                for number,relations in group.items():
                    relations=sorted(relations,key=lambda r:r['position']);target=relations[0]['target']
                    parentcols=','.join(identifier(r['target_column']) for r in relations)
                    db.execute('CREATE UNIQUE INDEX '+identifier('lab_fk_'+hashlib.sha256((t['name']+str(number)).encode()).hexdigest()[:16])+' ON '+identifier(target)+'('+parentcols+')')
            # Validate references independently; original DDL and triggers never execute.
            for t in tables:
                names=','.join(identifier(c['name']) for c in t['columns']);marks=','.join('?' for _ in t['columns'])
                db.executemany('INSERT INTO '+identifier(t['name'])+'('+names+') VALUES('+marks+')',[tuple(values[(t['name'],c['name'])][i] for c in t['columns']) for i in range(records)])
            for t in tables:
                for r in t['foreign_keys']:
                    query='SELECT count(*) FROM '+identifier(t['name'])+' a LEFT JOIN '+identifier(r['target'])+' b ON a.'+identifier(r['column'])+'=b.'+identifier(r['target_column'])+' WHERE b.'+identifier(r['target_column'])+' IS NULL'
                    if db.execute(query).fetchone()[0]:raise ValueError('Referência sintética não resolvida')
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Falha de integridade da cópia sintética')
        path.chmod(0o600)
    except BaseException:path.unlink(missing_ok=True);raise
    return dict(schema='sg.lab.shape.fixture.v1',status='generated',tables=len(tables),rows_per_table=records,
                coverage=spec['coverage'],foreign_keys='values_checked; source foreign-key DDL not installed',customer_database_modified=False)
