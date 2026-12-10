"""Compatibility entry point; all execution and summaries use the shared runner."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.test_runner import BATTERIES, run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('battery',choices=BATTERIES,default='block',nargs='?')
    parser.add_argument('--confirm-full',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.battery=='full' and not args.confirm_full:
        parser.error('Regressão total exige --confirm-full.')
    output=args.output or Path(tempfile.gettempdir())/'server-guardian-tests'/str(uuid4())
    summary,compact=run([],output.resolve(),battery=args.battery)
    print(json.dumps(compact,ensure_ascii=False,separators=(',',':')))
    return 0 if summary['status']=='passed' else 2


if __name__=='__main__':raise SystemExit(main())
