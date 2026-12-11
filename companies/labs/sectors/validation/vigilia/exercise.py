"""Measure independent timer results while an authorized API client runs."""
import json
import sqlite3
import threading
import time
from pathlib import Path

import fixture

root = Path.home() / 'vigilia'
target = root / 'shadow-ssh/sshd_config'
db = root / 'controller/events.sqlite'
subject = '/etc/ssh/sshd_config'
checks = []
errors = []
stop = threading.Event()


def client():
    token = fixture.key.read_text()
    while not stop.is_set():
        try:
            status, data = fixture.get('/pedidos', token)
            checks.append(status == 200 and fixture.digest(data) == fixture.digest(fixture.rows))
        except Exception as exc:
            errors.append(type(exc).__name__)
        stop.wait(.25)


def measurement(action, expected_coverage):
    with sqlite3.connect(db) as c:
        cursor = c.execute("select coalesce(max(rowid),0) from alerts").fetchone()[0]
        previous = c.execute("select collected from machines").fetchone()[0]
        start = time.monotonic()
        action()
        observations = 0
        alerts = []
        while time.monotonic()-start < 35:
            collected, coverage = c.execute("select collected,coverage from machines").fetchone()
            if collected > previous and json.loads(coverage)['files'].get(subject) == expected_coverage:
                observations += 1
                previous = collected
            alerts = c.execute("select rule from alerts where rowid>? and subject=? order by rowid", (cursor,subject)).fetchall()
            if alerts or observations >= 2:
                break
            time.sleep(.08)
        if observations == 0 and not alerts:
            raise RuntimeError('Sensor did not sample the expected state')
        return dict(observations=observations, rules=[a[0] for a in alerts],
                    elapsed_ms=round((time.monotonic()-start)*1000), coverage=expected_coverage)


if __name__=='__main__':
    saved=target.read_bytes()
    worker=threading.Thread(target=client)
    worker.start()
    try:
        results={'alteracao':measurement(lambda: target.write_bytes(saved+b'# vigilia\n'),'available'),
                 'perda_de_cobertura':measurement(target.unlink,'unavailable'),
                 'inalterado_indisponivel':measurement(lambda:None,'unavailable'),
                 'restauracao':measurement(lambda:target.write_bytes(saved),'available')}
    finally:
        target.write_bytes(saved)
        stop.set()
        worker.join()
    results['api']={'amostras':len(checks),'integras':sum(checks),'erros':errors}
    print(json.dumps(results))
    if not checks or not all(checks) or errors:raise SystemExit(2)
