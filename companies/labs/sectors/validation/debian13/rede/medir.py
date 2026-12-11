"""Sondas limitadas aos endereços fixos da fixture em uma VM de laboratório."""
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from urllib.error import URLError

ROOT = Path('/opt/sg-net')
sys.path.insert(0, str(ROOT / 'cliente'))
from application_probe import json_probe


def call(*args):
    return subprocess.run(args, text=True, capture_output=True, timeout=15)


def eventos(name):
    path = ROOT / ('log-' + name)
    return path.read_text().splitlines() if path.exists() else []


def probe(address, authority='aprovada', scheme='https'):
    os.environ['SSL_CERT_FILE'] = str(ROOT / 'certificados' / (authority + '.pem'))
    before = len(eventos('http' if scheme == 'http' else address))
    host = f'[{address}]' if ':' in address else address
    spec = dict(target=f'{scheme}://{host}/', headers_file=ROOT/'headers.json', expect={'ok': True})
    try:
        result = 'aceito' if json_probe(spec) else 'conteudo_divergente'
    except URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            result = f'certificado_recusado_{error.reason.verify_code}'
        else:
            result = type(error.reason).__name__
    except (TimeoutError, ValueError) as error:
        result = type(error).__name__
    records = eventos('http' if scheme == 'http' else address)[before:]
    return dict(resultado=result, requisicoes=len(records),
                com_credencial=sum(json.loads(line)['cabecalho'] for line in records))


def dns(name):
    name += '.guardian-net.test'
    call('resolvectl','flush-caches')
    try:
        addresses = sorted({r[4][0] for r in socket.getaddrinfo(name, None, socket.AF_INET)})
    except socket.gaierror:
        addresses = []
    detail = call('resolvectl','query','--type=A',name)
    return dict(enderecos=addresses, codigo=detail.returncode,
                detalhe=(detail.stdout + detail.stderr).strip())


def entrada(address):
    with socket.create_connection((address,18088),timeout=3):
        pass
    # A segunda ponta consulta exclusivamente o serviço de aceitação desta fixture.
    src = "import socket,sys; socket.create_connection((sys.argv[1],18088),timeout=2).close()"
    result = call('ip','netns','exec','sg-net','python3','-c',src,address)
    return dict(escuta_local=True, acessivel_do_par=result.returncode == 0,
                detalhe=result.stderr.splitlines()[-1:])


def main():
    os.environ['no_proxy'] = '*'
    os.environ['NO_PROXY'] = '*'
    header = ROOT/'headers.json'
    if not header.exists():
        with header.open('x') as f:
            os.fchmod(f.fileno(),0o600)
            json.dump({'Authorization':'Bearer guardian-lab-ficticio'},f)
    print(json.dumps(dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        saida={a:probe(a) for a in ('192.0.2.2','192.0.2.3','2001:db8:45::2','2001:db8:45::3')},
        tls={'ca_desconhecida':probe('192.0.2.2','outra'), 'nome_divergente':probe('192.0.2.4')},
        http=probe('192.0.2.2',scheme='http'),entrada={a:entrada(a) for a in ('192.0.2.1','2001:db8:45::1')},
        dns={n:dns(n) for n in ('valid','invalid')},
        politica_dns=call('resolvectl','status','sg-lab').stdout.strip(),
        contadores=call('nft','list','table','inet','guardian_https').stdout.strip()),
        indent=2,ensure_ascii=False))

if __name__=='__main__':
    main()
