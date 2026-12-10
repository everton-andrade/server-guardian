"""CLI for reproducible synthetic companies and explicit external-tool execution."""
import argparse
import json
from pathlib import Path
from .model import Profile,SECTORS
from .generate import generate
from .storage import export,check,outside,write


def suite(profiles,output):
    if not isinstance(profiles,list) or not 1<=len(profiles)<=16:raise ValueError('Use 1 to 16 company profiles')
    checked=[Profile.read(p) for p in profiles]
    if len({p.company for p in checked})!=len(checked) or sum(p.records for p in checked)>50000:raise ValueError('Unique companies and at most 50000 base records required')
    output=outside(output);output.mkdir(parents=True,mode=0o700);results=[]
    try:
        for profile in checked:results.append(export(generate(profile),output/profile.company))
    except BaseException:
        write(output/'suite.json',dict(schema='sg.lab.suite.v1',status='incomplete',completed=results));raise
    result=dict(schema='sg.lab.suite.v1',status='generated',synthetic=True,companies=results)
    write(output/'suite.json',result);return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='action',required=True)
    one=commands.add_parser('generate');one.add_argument('--company',required=True);one.add_argument('--sector',choices=SECTORS,required=True);one.add_argument('--records',type=int,default=20);one.add_argument('--seed',type=int,default=42);one.add_argument('--output',type=Path,required=True)
    many=commands.add_parser('suite');many.add_argument('profiles',type=Path);many.add_argument('--output',type=Path,required=True)
    verify=commands.add_parser('check');verify.add_argument('directory',type=Path)
    recovery=commands.add_parser('rehearse');recovery.add_argument('directory',type=Path)
    mock=commands.add_parser('serve');mock.add_argument('directory',type=Path);mock.add_argument('--prism',default='prism');mock.add_argument('--port',type=int,default=8788)
    aml=commands.add_parser('amlsim');aml.add_argument('--repository',type=Path,required=True);aml.add_argument('--python',type=Path,required=True);aml.add_argument('--output',type=Path,required=True);aml.add_argument('--seed',type=int,default=42)
    args=parser.parse_args(argv)
    try:
        if args.action=='generate':result=export(generate(Profile(args.company,args.sector,args.records,args.seed)),args.output)
        elif args.action=='suite':
            if args.profiles.stat().st_size>64000:raise ValueError('Profiles exceed 64 KB')
            result=suite(json.loads(args.profiles.read_text()),args.output)
        elif args.action=='check':result=check(args.directory)
        elif args.action=='rehearse':
            from .recovery import rehearse
            result=rehearse(args.directory)
        elif args.action=='serve':
            from .prism import serve,specification
            check(args.directory);expected=specification(json.loads((args.directory/'data.json').read_text()))
            if json.loads((args.directory/'openapi.json').read_text())!=expected:raise ValueError('Use the generated local static specification')
            return serve(args.directory/'openapi.json',args.prism,args.port)
        else:
            from .amlsim import graph
            result=graph(args.repository,args.python,args.output,args.seed)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,RuntimeError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='failed',error=str(exc)),ensure_ascii=False));return 1


if __name__=='__main__':raise SystemExit(main())
