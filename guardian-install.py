#!/usr/bin/env python3
import sys

if sys.version_info < (3, 10):
    raise SystemExit("Server Guardian requer Python 3.10 ou superior; use Ubuntu 22.04/24.04 ou Debian 13.")

from tools.release_install import main

if __name__ == "__main__":
    main()
