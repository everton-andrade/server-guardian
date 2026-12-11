"""Time the Guardian sensor with synthetic journal entries on the running guest."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns, time_ns

from sg00.event_sensor import Sensor
from security_events import EventStore


def measure():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        sensor = Sensor(root / "sensor")
        store = EventStore(root / "events.sqlite")
        def count():
            return sum(a["rule"] == "ssh_burst" for a in store.document()["alerts"])
        try:
            now = time_ns() // 1000
            events = [{"__CURSOR": str(i), "__REALTIME_TIMESTAMP": str(now+i),
                       "_SYSTEMD_UNIT": "ssh.service", "_UID": "0",
                       "MESSAGE": "Failed password for exemplo from 192.0.2.5 port 2345 ssh2"}
                      for i in range(5)]
            store.ingest("vm", "laboratorio", sensor.tick(events[:1]))
            initial = count()
            start = monotonic_ns()
            batch = sensor.tick(events[1:])
            store.ingest("vm", "laboratorio", batch)
            alerts = count()
            elapsed = (monotonic_ns()-start)/1e6
            store.ingest("vm", "laboratorio", batch)
            repeated = count()
            return dict(source="synthetic_journal", first=initial, burst=alerts,
                        duplicate=repeated, alert_ms=round(elapsed,3),
                        passed=(initial,alerts,repeated)==(0,1,1))
        finally:
            sensor.close()


if __name__ == "__main__":
    result = measure()
    print(json.dumps(result))
    raise SystemExit(0 if result["passed"] else 1)
