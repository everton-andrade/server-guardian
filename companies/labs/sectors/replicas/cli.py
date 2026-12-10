"""Generate an inspectable replica plan or explicitly prepare its disk and seed."""
import argparse
import json
from pathlib import Path
from .builder import plan,prepare


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['plan','prepare']);parser.add_argument('profile',type=Path)
    parser.add_argument('--approve-package',action='append',default=[]);parser.add_argument('--approve-service',action='append',default=[])
    parser.add_argument('--base',type=Path);parser.add_argument('--base-sha256');parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv)
    if args.profile.stat().st_size>64000:parser.error('Profile exceeds 64 KB')
    profile=json.loads(args.profile.read_text())
    options=dict(approved_packages=args.approve_package,approved_services=args.approve_service)
    if args.action=='prepare':
        if not all((args.base,args.base_sha256,args.output)):parser.error('prepare requires --base, --base-sha256 and --output')
        result=prepare(profile,args.base,args.base_sha256,args.output,**options)
    else:result=plan(profile,**options)
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
