"""Small explicit contracts; messages and addresses cannot inject mail headers."""
import hashlib
import json
import math
import re
from urllib.parse import urlsplit
from ..models import SaaSError


def invalid(message='Configuração de treinamento inválida.'):
    return SaaSError('invalid_training',message)


def text(value,maximum=120):
    if not isinstance(value,str) or not 1<=len(value.strip())<=maximum or any(ord(c)<32 or ord(c)==127 for c in value):
        raise invalid('Texto ausente, muito longo ou com caracteres de controle.')
    return value.strip()


def email(value):
    if not isinstance(value,str) or len(value)>254 or not re.fullmatch(r'[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?',value):
        raise invalid('Endereço de e-mail inválido.')
    local,domain=value.rsplit('@',1)
    if '..' in local or local.startswith('.') or local.endswith('.') or '..' in domain or len(local)>64:
        raise invalid('Endereço de e-mail inválido.')
    return local+'@'+domain.lower()


def integer(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise invalid('Número fora do intervalo permitido.')
    return value


def timestamp(value):
    if type(value) not in (float,int) or not math.isfinite(value) or not 0<=value<=32503680000:
        raise invalid('Horário UTC inválido.')
    return float(value)


def base_url(value):
    if not isinstance(value,str) or len(value)>300 or any(ord(c)<=32 for c in value):raise invalid()
    try:
        url=urlsplit(value);port=url.port
    except ValueError:raise invalid() from None
    if url.username or url.password or url.query or url.fragment or url.path not in ('','/') or not url.hostname:
        raise invalid('Use URL base sem caminho, credenciais ou parâmetros.')
    try:host=url.hostname.encode('idna').decode('ascii').lower()
    except UnicodeError:raise invalid() from None
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?',host) or '..' in host:raise invalid('Hostname DNS ou IPv4 inválido.')
    loopback=host in ('127.0.0.1','localhost')
    if url.scheme!='https' and not (url.scheme=='http' and loopback):
        raise invalid('Use HTTPS; HTTP é permitido somente em loopback para laboratório.')
    if port is not None and not 1<=port<=65535:raise invalid()
    suffix=':'+str(port) if port is not None and port!= {'http':80,'https':443}.get(url.scheme) else ''
    return url.scheme+'://'+host+suffix


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
