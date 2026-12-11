"""Sonda Debian local. Usa uma porta efêmera e entradas de journal fictícias."""
import json
from pathlib import Path
import socket
import tempfile
import time

from sg00.event_sensor import Sensor
from security_events import EventStore


def measure(directory):
    sensor = Sensor(directory / "sensor")
    store = EventStore(directory / "central" / "events.sqlite")
    marker = "MARCADOR-PRIVADO-DO-LAB"
    address = "192.0.2.51"

    def collect(entries):
        batch = sensor.tick(entries=entries, journal_status="available")
        store.ingest("cli", "Debian", batch)
        return batch

    def records(start, end):
        return [
            {"__CURSOR": f"lab-{i}", "_SYSTEMD_UNIT": "ssh.service", "_UID": "0",
             "__REALTIME_TIMESTAMP": str(time.time_ns() // 1000),
             "MESSAGE": f"Failed publickey for {marker} from {address}"}
            for i in range(start, end)
        ]

    def alerts(rule, subject):
        return sum(a["rule"] == rule and a["subject"] == subject for a in store.document()["alerts"])

    try:
        collect([])
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            endpoint = "127.0.0.1:" + str(listener.getsockname()[1])
            batch = collect(records(0, 4))
            below_threshold = alerts("ssh_burst", address) == 0
            listener_seen = alerts("listener_opened", endpoint) == 1
        last = collect(records(4, 5))
        store.ingest("cli", "Debian", last)
        return {
            "porta_loopback_detectada": listener_seen,
            "quatro_recusas_sem_alerta": below_threshold,
            "cinco_recusas_um_alerta_apos_reentrega": alerts("ssh_burst", address) == 1,
            "marcador_privado_ausente": marker not in json.dumps([batch, last, store.document(), store.recent_events()]),
            "porta_fechada_ao_final": endpoint not in sensor.get("listeners"),
        }
    finally:
        sensor.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        results = measure(Path(directory))
    print(json.dumps(results))
    raise SystemExit(not all(results.values()))
