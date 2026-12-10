"""Bootstrap for stable file/CLI entry points; never handles customer documents."""
from pathlib import Path
import sys

_root=next((p for p in Path(__file__).absolute().parents if (p/'holding/compat.py').is_file()),None)
if _root is None:raise ImportError('Server Guardian holding runtime unavailable')
if str(_root) not in sys.path:sys.path.insert(0,str(_root))
from holding.compat import load
