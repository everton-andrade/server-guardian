"""Replay offline do sensor e do Controller com registros fictícios, sem tráfego SSH."""
import json
import sys
import tempfile
import time
from pathlib import Path

repo = Path("/opt/guardian-bench/server-guardian")
sys.path[:0] = [str(repo / "sg-module00-controller-agent-v0.1"), str(repo / "tools")]
from sg00.event_sensor import Sensor
from security_events import EventStore


def replay():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        sensor = Sensor(root / "sensor")
        store = EventStore(root / "events.sqlite")
        now = int(time.time()) * 1000000
        entries = [{"__CURSOR": str(i), "__REALTIME_TIMESTAMP": str(now+i),
                    "_SYSTEMD_UNIT": "ssh.service", "_UID": "0",
                    "MESSAGE": "Failed password for exemplo from 192.0.2.5 port 2345 ssh2"}
                   for i in range(5)]
        try:
            def alerts():
                return sum(a["rule"] == "ssh_burst" for a in store.document()["alerts"])
            store.ingest("vm", "Debian CLI", sensor.tick(entries[:1]))
            first = alerts()
            batch = sensor.tick(entries[1:])
            store.ingest("vm", "Debian CLI", batch)
            burst = alerts()
            store.ingest("vm", "Debian CLI", batch)
            repeat = alerts()
            print(json.dumps(dict(source="synthetic_journal", after_one=first,
                                  after_five=burst, after_duplicate=repeat)))
            return (first, burst, repeat) == (0, 1, 1)
        finally:
            sensor.close()


if __name__ == "__main__":
    sys.exit(int(not replay()))
