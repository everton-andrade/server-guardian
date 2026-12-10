"""Local listeners and observed process/cgroup associations, not an Internet scan."""
import hashlib
import ipaddress
import json
from pathlib import Path
import re

from .diagnostic_queries import Queries


def interfaces(text):
    rows=json.loads(text)
    if not isinstance(rows,list) or len(rows)>128:raise ValueError('Invalid interface count')
    result=[]
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Invalid interface row')
        name=row.get('ifname')
        if not isinstance(name,str) or len(name)>64:raise ValueError('Invalid interface')
        addresses=[]
        entries=row.get('addr_info',[])
        if not isinstance(entries,list):raise ValueError('Invalid interface addresses')
        for entry in entries:
            if not isinstance(entry,dict):raise ValueError('Invalid address row')
            if len(addresses)>=32:raise ValueError('Too many interface addresses')
            addresses.append(str(ipaddress.ip_address(entry['local'])))
        result.append(dict(name=name,addresses=addresses))
    return result


def endpoint(value):
    address,port=value.rsplit(':',1);address=address.strip('[]');interface=None
    if not port.isdigit() or not 1<=int(port)<=65535:raise ValueError('Invalid listener port')
    if '%' in address:address,interface=address.split('%',1)
    if address!='*':address=str(ipaddress.ip_address(address))
    return address,int(port),interface


def service_for(pid,proc):
    try:
        with (proc/str(pid)/'cgroup').open() as f:text=f.read(4097)
        if len(text)>4096:return None
        units=re.findall(r'(?:^|/)([A-Za-z0-9_.@\\:-]{1,200}\.service)(?:/|$)',text,re.M)
        return units[-1] if units else None
    except (OSError,UnicodeError):return None


def listeners(text,links,proc):
    result=[];bad=0;truncated=False
    for line in text.splitlines():
        if len(result)>=64:truncated=True;break
        try:
            parts=line.split(None,6)
            if len(parts)<6 or parts[0] not in ('tcp','udp'):raise ValueError('Invalid socket row')
            address,port,zone=endpoint(parts[4]);tail=parts[6] if len(parts)>6 else ''
            found=re.findall(r'\("([^"\r\n]{1,80})",pid=(\d{1,10}),fd=\d+\)',tail)
            processes=[dict(name=name[:80],pid=int(pid)) for name,pid in found[:8]]
            associations=[service_for(p['pid'],proc) for p in processes]
            units=sorted({unit for unit in associations if unit})
            associated=bool(processes) and len(found)<=8 and all(associations)
            names=[row['name'] for row in links if address in row['addresses']]
            result.append(dict(protocol=parts[0],address=address,port=port,interface=zone or (names[0] if len(names)==1 else None),
                               binding='wildcard' if address=='*' or ipaddress.ip_address(address).is_unspecified else 'loopback' if ipaddress.ip_address(address).is_loopback else 'specific',
                               processes=processes,units=units,service_coverage='available' if associated else 'partial',internet_exposure='not_verified'))
        except (ValueError,IndexError):bad+=1
    return dict(status='partial' if bad or truncated else 'available',items=result,invalid_rows=bad,truncated=truncated)


def observe(query=None,proc=Path('/proc')):
    query=query or Queries(seconds=3)
    link_status='unavailable';links=[]
    reply=query('interfaces')
    try:
        if reply.get('status')=='available' and reply.get('exit_code')==0:links=interfaces(reply['text']);link_status='available'
    except (ValueError,KeyError,TypeError):pass
    reply=query('listeners')
    result=dict(status='unavailable',items=[],truncated=False)
    if reply.get('status')=='available' and reply.get('exit_code')==0:
        result=listeners(reply['text'],links,proc)
    result['observed_count']=len(result['items'])
    result['observed_sha256']=hashlib.sha256(json.dumps(result['items'],sort_keys=True).encode()).hexdigest()
    while len(json.dumps(dict(result,interfaces=links)).encode())>10000:
        result['truncated']=True;result['status']='partial'
        if result['items']:result['items'].pop()
        elif links:links.pop();link_status='partial'
        else:break
    return dict(schema='sg.listener-diagnostics.v1',**result,interfaces=links,interfaces_status=link_status,
                notes=['PID/serviço podem estar ocultos para a conta do Agent; ausência de associação não prova ausência de processo.',
                       'Listener local não comprova exposição pela Internet, firewall ou alcance de rede.'],changed=False)
