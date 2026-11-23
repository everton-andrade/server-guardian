"""Lab-only signed installation, audit and artifact acceptance via P3H executor."""
from __future__ import annotations
import os
from sg00_lynis_p3g_acceptance import main

if __name__ == '__main__':
    os.environ['SG00_LYNIS_P3H'] = '1'
    raise SystemExit(main())
