"""Read-only example API for Prism; an explicit HTTP process, not a business server."""
import shutil
import subprocess
from pathlib import Path

VERSION='5.14.2'


def specification(data):
    paths={}
    for table,rows in data['tables'].items():
        paths['/companies/'+data['company']+'/'+table]={
            'get':{'operationId':data['company'].replace('-','_')+'_'+table,'responses':{'200':{'description':'Synthetic static example, not live application state',
            'content':{'application/json':{'schema':{'type':'object','required':['synthetic','company','items'],'properties':{'synthetic':{'type':'boolean'},'company':{'type':'string'},'items':{'type':'array','items':{'type':'object'}}}},
            'example':{'synthetic':True,'company':data['company'],'items':rows[:25]}}}}}}}
    return dict(openapi='3.0.3',info=dict(title='SIMULADO — '+data['company'],version='1.0.0',description='Local static Prism examples; no authentication, transactions, payments or fiscal validity.'),paths=paths)


def command(spec,executable='prism',port=8788):
    if type(port) is not int or not 1024<=port<=65535 or port in (8000,8001,8080,8081,8082,8083,8085,9222,31460,50002):raise ValueError('Choose an unreserved high local port')
    path=Path(spec).resolve()
    if not path.is_file() or path.suffix!='.json':raise ValueError('Generated OpenAPI JSON required')
    actual=shutil.which(str(executable))
    if not actual:raise ValueError('Install @stoplight/prism-cli@'+VERSION+' in a separate local tools directory')
    if subprocess.check_output([actual,'--version'],text=True,timeout=10).strip()!=VERSION:raise ValueError('Use the tested Prism version '+VERSION)
    return [actual,'mock',str(path),'--host','127.0.0.1','--port',str(port)]


def serve(spec,executable='prism',port=8788):
    return subprocess.call(command(spec,executable,port))
