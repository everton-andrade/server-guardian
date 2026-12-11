"""Single-VM lab bridge. systemd isolates /etc/ssh and schedules this independently."""
from pathlib import Path

from event_sensor import Sensor
from security_events import EventStore

root = Path.home() / 'vigilia'
sensor = Sensor(root / 'sensor')
try:
    batch = sensor.tick()
finally:
    sensor.close()
EventStore(root / 'controller' / 'events.sqlite').ingest('local-lab', 'Debian CLI', batch)
