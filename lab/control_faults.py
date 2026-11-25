#!/usr/bin/env python3
"""Inject broker crashes and verify local recovery and legacy ownership on real VMs."""
import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"sg-module00-controller-agent-v0.1")]
from control_catalog import Catalog
from control_broker import request_new,verify_receipt
from controls_cli import remote
from sg_hardlinks import make_request as legacy_request
from sg00.identity import read_public
from manage import Lab


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--control",default="SG-03-HARDLINKS")
    args=p.parse_args()
    contributed=Catalog().lookup(args.control)
    parameter=contributed.parameter
    proc_path="/proc/sys/"+parameter.replace(".","/")
    baseline=0 if contributed.desired != 0 else 1
    lab=Lab(args.manifest.resolve())
    state=Path(lab.config["controller"])
    public=read_public(state/"identity.json","controller")
    output=lab.root/"results"/("faults-"+str(uuid4()))
    output.mkdir(mode=0o700,parents=True)
    results=[]
    for vm in lab.config["vms"]:
        pin=json.loads(Path(vm["broker_pin"]).read_text())
        target=dict(ssh_config=str(Path(lab.config["audit_controller"]).parent/(vm["name"]+".conf")),
                    known_hosts=lab.config["known_hosts"])
        cmd=["ssh","-F","/dev/null","-p",str(vm["port"]),"-i",lab.config["ssh_key"],
             "-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
             "-o","UserKnownHostsFile="+lab.config["known_hosts"],vm["user"]+"@127.0.0.1"]
        originals={key:int(lab.ssh(vm,"sudo cat /proc/sys/"+key.replace(".","/")).stdout)
                   for key in {parameter,"fs.protected_hardlinks"}}
        c=contributed
        try:
            lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(baseline))
            tx=str(uuid4())
            req=request_new(state,pin,c,tx,"apply","f"*64,baseline)
            wrapper="""import os,sys
sys.path.insert(0,'/opt/server-guardian-hardlinks/current')
import control_broker
from sysctl_engine import Sysctl
write=Sysctl.write
def interrupted(self,value):
    write(self,value)
    os._exit(75)
Sysctl.write=interrupted
control_broker.broker(sys.stdin.buffer.read(4097))
"""
            subprocess.run(cmd+["sudo tee /root/sg-control-crash.py >/dev/null"],input=wrapper.encode(),
                           check=True,capture_output=True,timeout=20)
            crashed=subprocess.run(cmd+["sudo python3 -I /root/sg-control-crash.py"],input=json.dumps(req).encode(),
                                   capture_output=True,timeout=30)
            assert crashed.returncode==75
            status=remote(target,state,pin,c,tx,"status","f"*64,baseline)
            assert status["result"]["phase"]=="preparing" and status["result"]["value_after"]==c.desired
            # Recovery also works when the live catalog entry has been removed by an update.
            declaration="/opt/server-guardian-hardlinks/current/controls/"+c.id+".json"
            lab.ssh(vm,"sudo mv "+declaration+" /root/sg-control-declaration.saved")
            try:
                recovered=json.loads(lab.ssh(vm,"sudo /opt/server-guardian-hardlinks/sg-controls recover "+tx+" --confirm").stdout)
            finally:
                lab.ssh(vm,"sudo mv /root/sg-control-declaration.saved "+declaration)
            verify_receipt(recovered,pin)
            assert recovered["result"]["value_after"]==baseline
            lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(originals[parameter]))
            # A generic transaction blocks a legacy application on the same resource.
            c=Catalog().lookup("SG-03-HARDLINKS")
            lab.ssh(vm,"sudo sysctl -qw fs.protected_hardlinks=0")
            generic_tx=str(uuid4())
            applied=remote(target,state,pin,c,generic_tx,"apply","d"*64,0)
            legacy_tx=str(uuid4())
            denied=subprocess.run(cmd+["sudo /opt/server-guardian-hardlinks/sg-hardlinks broker"],
                                  input=json.dumps(legacy_request(state,pin,"apply",legacy_tx)).encode(),
                                  capture_output=True,timeout=30)
            assert denied.returncode==2 and b"owned" in denied.stderr
            remote(target,state,pin,c,generic_tx,"rollback","d"*64,0)
            # A legacy transaction blocks a generic application.
            old=subprocess.run(cmd+["sudo /opt/server-guardian-hardlinks/sg-hardlinks broker"],
                               input=json.dumps(legacy_request(state,pin,"apply",legacy_tx)).encode(),
                               capture_output=True,check=True,timeout=30)
            denied=subprocess.run(cmd+["sudo /opt/server-guardian-hardlinks/sg-controls broker"],
                                  input=json.dumps(request_new(state,pin,c,str(uuid4()),"apply","e"*64,1)).encode(),
                                  capture_output=True,timeout=30)
            assert denied.returncode==2 and b"owned" in denied.stderr
            legacy_restored=json.loads(lab.ssh(vm,"sudo /opt/server-guardian-hardlinks/sg-controls recover "+legacy_tx+" --legacy --confirm").stdout)
            verify_receipt(legacy_restored,pin)
            assert legacy_restored["result"]["value_after"]==0
            results.append(dict(machine=vm["name"],interrupted=status,recovered=recovered,
                                legacy_recovered=legacy_restored,ownership_checks="passed"))
            # Export only this test's transactions; the reusable journal keeps growing.
            ids=(tx,generic_tx,legacy_tx)
            code=("import sqlite3,json; c=sqlite3.connect('/var/lib/server-guardian-hardlinks/changes.sqlite3'); "
                  "print(json.dumps([json.loads(r[0]) for r in c.execute("
                  "'SELECT receipt FROM control_events WHERE transaction_id IN (?,?,?) ORDER BY sequence',"
                  +repr(ids)+")]))")
            events=json.loads(lab.ssh(vm,"sudo python3 -c "+shlex.quote(code),timeout=60).stdout)
            for event in events:verify_receipt(event,pin,public)
            (output/(vm["name"]+"-receipts.json")).write_text(json.dumps(events,indent=2))
            print(vm["name"],"PASS crash recovery, saved declaration, legacy ownership",flush=True)
        finally:
            for key,value in originals.items():
                lab.ssh(vm,"sudo sysctl -qw "+key+"="+str(value))
    # The common broker refuses the same backup on a different boot.
    vm=lab.config["vms"][0]
    c=contributed
    pin=json.loads(Path(vm["broker_pin"]).read_text())
    target=dict(ssh_config=str(Path(lab.config["audit_controller"]).parent/(vm["name"]+".conf")),
                known_hosts=lab.config["known_hosts"])
    original=int(lab.ssh(vm,"sudo cat "+proc_path).stdout)
    reboot_baseline=original if c.declaration["scope"]=="persistent" else baseline
    lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(reboot_baseline))
    tx=str(uuid4())
    crossboot_apply=remote(target,state,pin,c,tx,"apply","c"*64,reboot_baseline)
    try:
        lab.down(vm);lab.up(vm)
        if c.declaration["scope"]=="persistent":
            pending=remote(target,state,pin,c,tx,"rollback","c"*64,reboot_baseline)
            assert pending["result"]["persistence"]["reboot_required"]
            lab.down(vm);lab.up(vm)
            complete=remote(target,state,pin,c,tx,"status","c"*64,reboot_baseline)
            assert complete["result"]["phase"]=="restored"
            (output/'crossboot-receipts.json').write_text(json.dumps(dict(
                applied=crossboot_apply,pending=pending,restored=complete),indent=2))
            print("PASS persistent rollback confirmed after second boot",flush=True)
        else:
            try:
                remote(target,state,pin,c,tx,"rollback","c"*64,baseline)
            except subprocess.CalledProcessError as exc:
                assert b"No transaction on this boot" in exc.stderr
            else:
                raise AssertionError("old boot backup accepted")
            print("PASS common broker rejected a backup from a prior boot",flush=True)
    finally:
        lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(original))
    (output/"faults.json").write_text(json.dumps(results,indent=2))
    print(output,flush=True)


if __name__=="__main__":
    main()
