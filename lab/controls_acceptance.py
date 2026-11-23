#!/usr/bin/env python3
"""Real-VM acceptance for contributed runtime controls. Disposable laboratory only."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"sg-module00-controller-agent-v0.1")]
from control_catalog import Catalog
from control_broker import request_new, verify_receipt
from controls_cli import remote
from control_plans import create_plan, run_plan, reconcile
from fleet_service import fleet_document
from sg00.identity import read_public
from manage import Lab


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--groups-only", action="store_true")
    p.add_argument("--control", action="append", help="Homologar somente estes controles; o primeiro também passa pelo teste em grupo")
    args = p.parse_args()
    catalog = Catalog()
    selected = [catalog.lookup(cid) for cid in args.control] if args.control else catalog.controls
    group_control = selected[0] if args.control else catalog.lookup("SG-03-DMESG")
    group_key = group_control.parameter
    group_path = "/proc/sys/"+group_key.replace(".", "/")
    group_baseline = 0 if group_control.desired != 0 else 1
    lab = Lab(args.manifest.resolve())
    controller = Path(lab.config["controller"])
    controller_doc = read_public(controller/"identity.json","controller")
    output = lab.root/"results"/("controls-"+str(uuid4()))
    output.mkdir(mode=0o700,parents=True)
    journal = lab.root/"frota"/"journal.sqlite"
    records = []
    vm_by_name = {v["name"]:v for v in lab.config["vms"]}
    app = lab.root/"aplicacoes.json"
    for group in (app,lab.root/"bancos.json"):
        config = json.loads(group.read_text())
        registry = json.loads((group.parent/config["registry"]).read_text())
        config["hardening"] = {t["name"]:dict(broker_pin=vm_by_name[t["name"]]["broker_pin"],
                                              controller_state=str(controller)) for t in registry["targets"]}
        group.write_text(json.dumps(config,indent=2))
    def target(vm):
        return dict(ssh_config=str(Path(lab.config["audit_controller"]).parent/(vm["name"]+".conf")),
                    known_hosts=lab.config["known_hosts"])
    def wire(vm, req, allow_failure=False, command=None):
        cmd = ["ssh","-F","/dev/null","-p",str(vm["port"]),"-i",lab.config["ssh_key"],
               "-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
               "-o","UserKnownHostsFile="+lab.config["known_hosts"],vm["user"]+"@127.0.0.1",
               command or "sudo -n /opt/server-guardian-hardlinks/sg-controls broker"]
        result = subprocess.run(cmd,input=json.dumps(req).encode(),capture_output=True,timeout=35)
        if allow_failure:
            assert result.returncode != 0
            return result.stderr.decode()
        result.check_returncode()
        signed = json.loads(result.stdout)
        verify_receipt(signed,json.loads(Path(vm["broker_pin"]).read_text()),controller_doc,req)
        return signed
    for vm in ([] if args.groups_only else lab.config["vms"]):
        pin = json.loads(Path(vm["broker_pin"]).read_text())
        platform = lab.ssh(vm,"cat /etc/os-release; uname -r; readlink /opt/server-guardian-hardlinks/current").stdout
        release={}
        for line in platform.splitlines():
            if "=" in line:
                key,value=line.split("=",1)
                release[key]=value.strip('"')
        for control in selected:
            if not control.applicable(release):
                continue
            parameter = control.parameter
            original = int(lab.ssh(vm,"sudo cat /proc/sys/"+parameter.replace(".","/")).stdout)
            baseline = 0 if control.desired != 0 else 1
            try:
                lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(baseline))
                tx = str(uuid4())
                before = remote(target(vm),controller,pin,control,tx,"status","0"*64,"any")
                applied = remote(target(vm),controller,pin,control,tx,"apply","a"*64,baseline)
                again = remote(target(vm),controller,pin,control,tx,"apply","a"*64,baseline)
                assert applied["result"]["value_after"]==control.desired and again["result"]["phase"]=="applied"
                replay = request_new(controller,pin,control,tx,"status","a"*64,baseline)
                wire(vm,replay)
                assert "replay" in wire(vm,replay,True).lower()
                other = next(c for c in catalog.controls if c.id != control.id)
                altered = request_new(controller,pin,control,tx,"status","a"*64,baseline)
                altered["parameter"] = other.binding("a"*64,0)
                assert "Signature" in wire(vm,altered,True)
                # Simulate Controller signing-key unavailability. Recovery uses local root.
                key = controller/"private.key"
                offline = controller/"private.key.offline"
                key.rename(offline)
                try:
                    restored = json.loads(lab.ssh(vm,"sudo /opt/server-guardian-hardlinks/sg-controls recover "+tx+" --confirm").stdout)
                finally:
                    offline.rename(key)
                verify_receipt(restored,pin)
                assert restored["result"]["value_after"]==baseline
                status = remote(target(vm),controller,pin,control,tx,"status","a"*64,baseline)
                assert status["result"]["local_recoveries"]
                records.append(dict(machine=vm["name"],control=control.declaration,platform=platform,
                                    before=before,applied=applied,repeated=again,recovery=restored,reconciled=status))
                (output/"homologation.json").write_text(json.dumps(records,indent=2))
                print(vm["name"],control.id,"PASS apply, repeat, replay, tamper, local recovery",flush=True)
            finally:
                lab.ssh(vm,"sudo sysctl -qw "+parameter+"="+str(original))
    # An external operator changes the value after approval: do not overwrite it.
    previous=app.read_text()
    saved={}
    try:
        config=json.loads(previous)
        config["checks"]=[]
        app.write_text(json.dumps(config))
        for name in ("ubuntu","noble"):
            saved[name]=int(lab.ssh(vm_by_name[name],"sudo cat "+group_path).stdout)
            lab.ssh(vm_by_name[name],"sudo sysctl -qw "+group_key+"="+str(group_baseline))
        planfile=output/"drift-plan.json"
        create_plan(app,journal,group_control.id,planfile)
        lab.ssh(vm_by_name["ubuntu"],"sudo sysctl -qw "+group_key+"="+str(group_control.desired))
        result=run_plan(app,journal,planfile,True,"lab-external-change")
        assert result["status"]=="paused"
        assert [s["status"] for s in result["steps"]]==["precheck_failed","queued"]
        assert "Valor alterado" in result["steps"][0]["detail"]["reason"]
        assert int(lab.ssh(vm_by_name["ubuntu"],"sudo cat "+group_path).stdout)==group_control.desired
        assert int(lab.ssh(vm_by_name["noble"],"sudo cat "+group_path).stdout)==group_baseline
        (output/"drift-conflict.json").write_text(json.dumps(result,indent=2))
        print("PASS changed initial value preserved; no apply or rollback; peer queued",flush=True)
    finally:
        app.write_text(previous)
        for name,value in saved.items():
            lab.ssh(vm_by_name[name],"sudo sysctl -qw "+group_key+"="+str(value))
    # Real pilot failure injected through an HTTP service check on the Controller.
    from http.server import BaseHTTPRequestHandler,HTTPServer
    from threading import Thread
    class Health(BaseHTTPRequestHandler):
        count = 0
        def do_GET(self):
            Health.count += 1
            self.send_response(204 if Health.count==1 else 503)
            self.end_headers()
        def log_message(self,*args):
            pass
    service=HTTPServer(("127.0.0.1",0),Health)
    thread=Thread(target=service.serve_forever,daemon=True)
    thread.start()
    previous=app.read_text()
    originals={}
    try:
        config=json.loads(previous)
        config["checks"]=[dict(name="Falha injetada depois da piloto",type="http",
                               target=f"http://127.0.0.1:{service.server_port}/health")]
        app.write_text(json.dumps(config))
        for name in ("ubuntu","noble"):
            vm=vm_by_name[name]
            originals[name]=int(lab.ssh(vm,"sudo cat "+group_path).stdout)
            lab.ssh(vm,"sudo sysctl -qw "+group_key+"="+str(group_baseline))
        planfile=output/"pilot-plan.json"
        plan=create_plan(app,journal,group_control.id,planfile)
        result=run_plan(app,journal,planfile,True,"lab-operator")
        assert result["status"]=="paused"
        assert [(s["target"],s["status"]) for s in result["steps"]]==[("ubuntu","restored"),("noble","queued")]
        assert int(lab.ssh(vm_by_name["noble"],"sudo cat "+group_path).stdout)==group_baseline
        (output/"pilot-failure.json").write_text(json.dumps(result,indent=2))
        print("PASS pilot restored; peer untouched after service failure",flush=True)
    finally:
        app.write_text(previous)
        for name,value in originals.items():
            lab.ssh(vm_by_name[name],"sudo sysctl -qw "+group_key+"="+str(value))
        service.shutdown();service.server_close();thread.join()
    # Successful batch and local recovery reconciled using the actual Controller path.
    saved={}
    try:
        for name in ("ubuntu","noble"):
            saved[name]=int(lab.ssh(vm_by_name[name],"sudo cat "+group_path).stdout)
            lab.ssh(vm_by_name[name],"sudo sysctl -qw "+group_key+"="+str(saved[name] if group_control.declaration["scope"]=="persistent" else group_baseline))
        planfile=output/"success-plan.json"
        plan=create_plan(app,journal,group_control.id,planfile)
        result=run_plan(app,journal,planfile,True,"lab-operator")
        while result["status"]=="pending_reboot":
            waiting=[step for step in result["steps"] if step["status"]=="pending_reboot"]
            assert len(waiting)==1
            vm=vm_by_name[waiting[0]["target"]]
            lab.down(vm);lab.up(vm)
            result=reconcile(app,journal,plan["id"])
            if result["status"]!="completed":
                result=run_plan(app,journal,planfile,True,"lab-operator")
        assert result["status"]=="completed"
        assert run_plan(app,journal,planfile,True)["status"]=="completed"
        for entry in plan["targets"]:
            vm=vm_by_name[entry["name"]]
            local=json.loads(lab.ssh(vm,"sudo /opt/server-guardian-hardlinks/sg-controls recover "+entry["transaction_id"]+" --confirm",check=False).stdout)
            verify_receipt(local,json.loads(Path(vm["broker_pin"]).read_text()))
            if local["result"].get("persistence",{}).get("reboot_required"):
                lab.down(vm);lab.up(vm)
        result=reconcile(app,journal,plan["id"])
        assert all(s["status"]=="restored" for s in result["steps"])
        (output/"batch-reconciled.json").write_text(json.dumps(result,indent=2))
        print("PASS successful batch and local-recovery reconciliation",flush=True)
    finally:
        for name,value in saved.items():
            lab.ssh(vm_by_name[name],"sudo sysctl -qw "+group_key+"="+str(value))
    # Sampling rotates without changing explicit full-group collection.
    a,_=fleet_document(app,journal,"sample")
    b,_=fleet_document(app,journal,"sample")
    def touched(d):
        last=d["rounds"][-1]["run_id"]
        return {m["name"] for m in d["machines"] if m["history"][-1]["run_id"]==last}
    assert touched(a)!=touched(b) and len(touched(a))==len(touched(b))==1
    (output/"homologation.json").write_text(json.dumps(records,indent=2))
    print("PASS rotating audit sample",flush=True)
    if records:
        from collect_homologation import collect
        collect(output/"homologation.json",output/"reviewable-homologation",
                control_ids=[c.id for c in selected])
    print(output,flush=True)


if __name__=="__main__":
    main()
