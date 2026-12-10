"""OS-owner read-only worker. Only schedules approved through authenticated CLI run."""
import json
from .models import SaaSError


def tick(machines,limit=32):
    if type(limit) is not int or not 1<=limit<=32:raise SaaSError('invalid_input','Worker aceita de 1 a 32 coletas por chamada.')
    service=machines.service;items=[]
    with service.store.transaction() as db:
        organizations=[r[0] for r in db.execute('SELECT s.organization_id FROM machine_schedules s JOIN organizations o ON o.id=s.organization_id WHERE o.active=1 AND (s.last_started IS NULL OR s.last_started+s.interval_seconds<=?) ORDER BY s.last_started,s.organization_id LIMIT 32',(service.auth.clock(),))]
    for organization in organizations:
        if len(items)>=limit:break
        with service.store.transaction() as db:
            row=db.execute('SELECT s.* FROM machine_schedules s JOIN organizations o ON o.id=s.organization_id WHERE s.organization_id=? AND o.active=1',(organization,)).fetchone()
            now=service.auth.clock()
            if row is None or (row['last_started'] is not None and now<row['last_started']+row['interval_seconds']):continue
            db.execute('UPDATE machine_schedules SET last_started=? WHERE organization_id=?',(now,organization))
            selected=[dict(r) for r in db.execute('SELECT * FROM machines WHERE organization_id=? ORDER BY last_attempt,(SELECT COALESCE(MAX(id),0) FROM machine_observations WHERE machine_id=machines.id),id LIMIT ?',(organization,limit-len(items)))]
        for row in selected:
            reply=None;error=None
            try:
                reply=machines.collector(json.loads(row['connection']));machines.validate_reply(json.loads(row['connection']),reply)
            except Exception as exc:error=type(exc).__name__
            with service.store.transaction() as db:
                live=db.execute('SELECT m.* FROM machines m JOIN organizations o ON o.id=m.organization_id WHERE m.id=? AND o.active=1',(row['id'],)).fetchone()
                if live is None:continue
                now=service.auth.clock()
                if error:
                    db.execute('UPDATE machines SET last_attempt=?,last_error=? WHERE id=?',(now,error,row['id']))
                else:
                    drift=machines.drift(json.loads(live['baseline']),reply['result']['inventory'])
                    machines.record(db,row['id'],reply,drift,now)
                    db.execute('UPDATE machines SET last_attempt=?,last_verified=?,last_error=NULL WHERE id=?',(now,now,row['id']))
                items.append(dict(id=row['id'],status='unavailable' if error else 'collected'))
    return dict(scope='scheduled_read_only_os_owner',items=items)
