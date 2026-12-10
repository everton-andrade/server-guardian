#!/usr/bin/env python3
"""Create an isolated training lab with random credentials; sends no external email."""
import argparse
import json
import os
from pathlib import Path
import secrets
from tools.saas import SaaS
from tools.saas.models import SaaSError
from tools.saas.storage import outside_code
from tools.saas.cli import save_session
from tools.saas.training import Training


def prepare(directory,port):
    directory=Path(directory).absolute();outside_code(directory)
    directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    service=SaaS(directory/'state');owner_secret=secrets.token_urlsafe(24);admin_secret=secrets.token_urlsafe(24)
    service.bootstrap('proprietario',owner_secret);token=service.auth.login('proprietario',owner_secret)
    save_session(service.store.directory/'session.token',token)
    org=service.create_organization(token,'Laboratório de treinamento')['id']
    service.create_user(token,org,'gestor','admin',admin_secret)
    training=Training(service);training.participant(token,org,'Pessoa de teste','pessoa@empresa.test','piloto',True)
    plan=training.create(token,org,'Primeiro exercício','piloto','http://127.0.0.1:'+str(port))
    for name,body in [('ACESSO-LOCAL.txt','SOMENTE LABORATÓRIO — NÃO COMPARTILHAR\nPortal: http://127.0.0.1:'+str(port)+'\nUsuário: gestor\nSenha: '+admin_secret+'\n\nConta de manutenção CLI: proprietario\nSenha: '+owner_secret+'\n'),('laboratorio.json',json.dumps(dict(organization=org,state=str(service.store.directory),campaign=plan['campaign']['id']),indent=2)+'\n')]:
        fd=os.open(directory/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(body)
    return training,org,directory/'ACESSO-LOCAL.txt'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--serve',action='store_true');parser.add_argument('--port',type=int,default=8777);args=parser.parse_args()
    from tools.saas.training.validation import integer
    integer(args.port,1,65535)
    training,org,credentials=prepare(args.output,args.port)
    print('Laboratório criado. Credenciais aleatórias no arquivo privado: '+str(credentials))
    print('Nenhuma campanha foi aprovada ou enviada. Abra o portal, revise a mensagem e aprove somente o laboratório.')
    if args.serve:
        from tools.saas.training.web import create_server
        server=create_server(training,org,args.port)
        print('Abra http://127.0.0.1:'+str(server.server_port)+' e entre como gestor. Ctrl+C encerra o portal.',flush=True)
        try:server.serve_forever(poll_interval=.2)
        except KeyboardInterrupt:pass
        finally:server.server_close()


if __name__=='__main__':
    try:main()
    except (OSError,ValueError,SaaSError):raise SystemExit('Não foi possível criar o laboratório. Use pasta nova fora do código e porta disponível; preserve o estado anterior.')
