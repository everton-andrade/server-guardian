#!/usr/bin/env python3
"""Central de eventos: sensor, coleta autenticada e exportação."""
import sys
from pathlib import Path
ROOT = Path(__file__).absolute().parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'sg-module00-controller-agent-v0.1')]
from event_monitor import main
if __name__ == '__main__':
    raise SystemExit(main())
