"""Explicit local metadata collection. No table-row reads and no network client."""
import json
from pathlib import Path
import sqlite3
from contextlib import closing

MAX_FILE=4*1024*1024


def local_file(path):
    path=Path(path).absolute()
    if path.is_symlink() or not path.is_file():raise ValueError('Selecione arquivo local regular, sem link')
    return path


def affinity(declared):
    value=declared.upper()
    if 'INT' in value:return 'INTEGER'
    if any(s in value for s in ('CHAR','CLOB','TEXT')):return 'TEXT'
    if 'BLOB' in value or not value:return 'BLOB'
    if any(s in value for s in ('REAL','FLOA','DOUB')):return 'REAL'
    return 'NUMERIC'


def selection(names):
    if not isinstance(names,list) or not 1<=len(names)<=32 or len(set(names))!=len(names) or any(not isinstance(n,str) or not 1<=len(n)<=128 for n in names):raise ValueError('Selecione de 1 a 32 tabelas/modelos distintos')


def sqlite_schema(path,tables,*,connect=sqlite3.connect):
    path=local_file(path);selection(tables);result=[]
    with closing(connect(path.as_uri()+'?mode=ro',uri=True,timeout=3)) as db:
        db.execute('PRAGMA query_only=ON');db.execute('PRAGMA trusted_schema=OFF');db.execute('BEGIN')
        for table in tables:
            kind=db.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name=?",(table,)).fetchone()
            if not kind or kind[0]!='table' or table.startswith('sqlite_'):raise ValueError('Somente tabelas comuns selecionadas são aceitas')
            columns=[dict(name=r[0],type=affinity(r[1]),nullable=not bool(r[2]),pk=r[3]) for r in db.execute('SELECT name,type,"notnull",pk FROM pragma_table_xinfo(?) WHERE hidden=0',(table,))]
            if not 1<=len(columns)<=128:raise ValueError('Tabela excede limite de colunas')
            foreign=[dict(group=r[0],position=r[1],target=r[2],column=r[3],target_column=r[4]) for r in db.execute('SELECT id,seq,"table","from","to" FROM pragma_foreign_key_list(?)',(table,))]
            if len(foreign)>256:raise ValueError('Tabela excede limite de relações')
            result.append(dict(name=table,columns=columns,foreign_keys=foreign))
    return dict(kind='sqlite',tables=result,applications=[],coverage='columns_primary_and_foreign_keys_only',not_collected=['rows','row_counts','defaults','check_expressions','triggers','views','credentials','file_path'])


def read_json(path):
    path=local_file(path)
    if path.stat().st_size>MAX_FILE:raise ValueError('Arquivo excede 4 MiB')
    return json.loads(path.read_text())


def openapi_schema(path,models):
    value=read_json(path);selection(models)
    if not isinstance(value,dict) or not str(value.get('openapi','')).startswith('3.'):raise ValueError('Use OpenAPI 3 em JSON local')
    schemas=value.get('components',{}).get('schemas',{});tables=[]
    types={'string':'TEXT','integer':'INTEGER','number':'REAL','boolean':'INTEGER'}
    for name in models:
        model=schemas.get(name)
        if not isinstance(model,dict) or model.get('type')!='object' or not 1<=len(model.get('properties',{}))<=128:raise ValueError('Selecione modelos de objeto simples')
        columns=[]
        for field,definition in model['properties'].items():
            if not isinstance(field,str) or len(field)>128 or not isinstance(definition,dict) or '$ref' in definition or definition.get('type') not in types:raise ValueError('Modelos aninhados/referências exigem adaptação explícita')
            columns.append(dict(name=field,type=types[definition['type']],nullable=field not in model.get('required',[]),pk=0))
        tables.append(dict(name=name,columns=columns,foreign_keys=[]))
    return dict(kind='openapi',tables=tables,applications=[],coverage='selected_primitive_models_only',not_collected=['examples','defaults','descriptions','servers','security_schemes','external_references','file_path'])


def settings(path):
    value=read_json(path)
    if not isinstance(value,dict) or set(value)!={'schema','os','applications'} or value['schema']!='sg.lab.settings.v1':raise ValueError('Configuração fora do contrato permitido')
    system=value['os']
    if not isinstance(system,dict) or set(system)!={'id','major'} or system['id'] not in ('debian','ubuntu','rocky') or type(system['major']) is not int or not 1<=system['major']<=100:raise ValueError('Informe somente SO e versão principal')
    apps=value['applications']
    if not isinstance(apps,list) or len(apps)>32:raise ValueError('Até 32 aplicações')
    for app in apps:
        if not isinstance(app,dict) or set(app)!={'kind','major'} or app['kind'] not in ('database','web','worker','desktop') or type(app['major']) is not int or not 0<=app['major']<=10000:raise ValueError('Somente categoria e versão principal de aplicação')
    return dict(kind='settings',os=system,applications=apps,tables=[],coverage='operator_declared',not_collected=['credentials','paths','hosts','environment','rows'])


def manual():return dict(kind='manual',tables=[],applications=[],coverage='sector_template_only',not_collected=['customer_system','rows','credentials'])


def validate_source(value):
    common={'kind','tables','applications','coverage','not_collected'}
    if not isinstance(value,dict) or value.get('kind') not in ('manual','sqlite','openapi','settings') or set(value)!=(common|({'os'} if value['kind']=='settings' else set())):raise ValueError('Metadados fora do contrato local')
    if not isinstance(value['tables'],list) or len(value['tables'])>32 or not isinstance(value['applications'],list) or len(value['applications'])>32:raise ValueError('Limite de metadados excedido')
    if value['kind'] in ('manual','settings') and value['tables']:raise ValueError('Fonte declarativa não inclui tabelas')
    names=set()
    def name(text):
        if not isinstance(text,str) or not 1<=len(text)<=128 or '\x00' in text:raise ValueError('Identificador estrutural inválido')
    for table in value['tables']:
        if not isinstance(table,dict) or set(table)!={'name','columns','foreign_keys'}:raise ValueError('Tabela inválida')
        name(table['name'])
        if table['name'] in names:raise ValueError('Tabela duplicada')
        names.add(table['name']);columns=set()
        if not isinstance(table['columns'],list) or not 1<=len(table['columns'])<=128 or not isinstance(table['foreign_keys'],list) or len(table['foreign_keys'])>256:raise ValueError('Tabela excede limites')
        for column in table['columns']:
            if not isinstance(column,dict) or set(column)!={'name','type','nullable','pk'}:raise ValueError('Coluna inválida')
            name(column['name'])
            if column['name'] in columns or column['type'] not in ('TEXT','INTEGER','REAL','NUMERIC','BLOB') or type(column['nullable']) is not bool or type(column['pk']) is not int or not 0<=column['pk']<=128:raise ValueError('Contrato de coluna inválido')
            columns.add(column['name'])
        for relation in table['foreign_keys']:
            if not isinstance(relation,dict) or set(relation)!={'group','position','target','column','target_column'}:raise ValueError('Relação inválida')
            for field in ('target','column'):name(relation[field])
            if relation['target_column'] is not None:name(relation['target_column'])
            if any(type(relation[f]) is not int or not 0<=relation[f]<=256 for f in ('group','position')):raise ValueError('Índice de relação inválido')
    if value['kind']=='settings':
        if not isinstance(value['os'],dict) or value['os'].get('id') not in ('debian','ubuntu','rocky') or type(value['os'].get('major')) is not int or not 1<=value['os']['major']<=100 or set(value['os'])!={'id','major'}:raise ValueError('SO inválido')
    for app in value['applications']:
        if not isinstance(app,dict) or set(app)!={'kind','major'} or app['kind'] not in ('database','web','worker','desktop') or type(app['major']) is not int or not 0<=app['major']<=10000:raise ValueError('Aplicação inválida')
    return value


def choices(path,kind):
    if kind=='sqlite':
        path=local_file(path)
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3)) as db:
            db.execute('PRAGMA query_only=ON');db.execute('PRAGMA trusted_schema=OFF')
            names=[r[0] for r in db.execute("SELECT name FROM pragma_table_list WHERE schema='main' AND type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 101")]
    else:
        document=read_json(path);models=document.get('components',{}).get('schemas',{})
        if not isinstance(models,dict):raise ValueError('OpenAPI sem modelos')
        names=sorted(name for name,model in models.items() if isinstance(model,dict) and model.get('type')=='object')
    if not 1<=len(names)<=100:raise ValueError('Fonte deve oferecer de 1 a 100 tabelas/modelos; selecione via CLI para fontes maiores')
    return names
