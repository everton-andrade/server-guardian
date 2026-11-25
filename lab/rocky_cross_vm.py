"""Native Rocky Controller/Agent and password scenarios for the QEMU lab runner."""

import json
from pathlib import Path
import shlex

from fresh_install_acceptance import command, send
from isolation_scenarios import tunnel


def pair(matrix):
    head = matrix.provision("pair-controller")
    arm = matrix.provision("pair-peer")
    for context in (head, arm):
        matrix.install_api(context)
    lab, vm = head["lab"], head["vm"]
    other, target = arm["lab"], arm["vm"]
    python = "/home/tester/native-controller/current/venv/bin/python"
    tree = "/home/tester/native-controller/current/src"
    folder = matrix.root / "reports/native-controller-agent"
    folder.mkdir(parents=True, exist_ok=True)

    def native(script):
        send(lab, vm, script.encode(), "cat > /home/tester/native-step.py")
        return json.loads(command(lab, vm, python + " /home/tester/native-step.py", timeout=300))

    def record(label, data):
        (folder / (label + ".json")).write_text(json.dumps(data, indent=2))
        return data

    head_machine = command(lab, vm, "cat /etc/machine-id").strip()
    arm_machine = command(other, target, "cat /etc/machine-id").strip()
    assert head_machine != arm_machine
    record("physical-identities", dict(controller_machine_id=head_machine, agent_machine_id=arm_machine,
                                       scope="Two ephemeral QEMU guests with distinct pinned host keys"))
    output = command(lab, vm,
                     "PIP_NO_INDEX=1 PIP_FIND_LINKS=/home/tester/wheels python3 "
                     "/home/tester/source-a/server-guardian/guardian-install.py "
                     "--prefix /home/tester/native-controller install "
                     "--source /home/tester/source-a/server-guardian --role controller "
                     "--wheelhouse /home/tester/wheels", timeout=900)
    (folder / "controller-install.log").write_text(output)
    public = command(lab, vm, python + " -m sg00.provision controller-init --state /home/tester/native-head")
    send(other, target, public.encode(), "cat > /home/tester/native-head-public.json")
    agent = command(other, target,
                    "/home/tester/guardian/current/venv/bin/python -m sg00.provision agent-init "
                    "--state /home/tester/native-arm --controller-public /home/tester/native-head-public.json")
    send(lab, vm, agent.encode(), "cat > /home/tester/native-arm-public.json")
    send(lab, vm, ("[10.0.2.2]:32332 " + " ".join((arm["private"] / "host.pub").read_text().split()[:2])
                   + "\n").encode(), "cat > /home/tester/native-known-hosts")
    for name, remote_command in [
        ("audit", "/home/tester/native-pair-entry"),
        ("broker", "sudo -n /opt/server-guardian-hardlinks/sg-controls broker"),
    ]:
        command(lab, vm, "ssh-keygen -q -t ed25519 -N '' -f /home/tester/native-" + name + "-key")
        key = command(lab, vm, "cat /home/tester/native-" + name + "-key.pub").strip()
        line = 'restrict,command="' + remote_command + '" ' + key + "\n"
        send(other, target, line.encode(), "cat >> /home/tester/.ssh/authorized_keys")
        config = ("Host default\n HostName 10.0.2.2\n User tester\n Port 32332\n"
                  " IdentityFile /home/tester/native-" + name + "-key\n")
        send(lab, vm, config.encode(), "cat > /home/tester/native-" + name + ".conf")
    send(other, target,
         b"#!/bin/sh\nexec /home/tester/guardian/current/venv/bin/python -m sg00.agent --state /home/tester/native-arm\n",
         "cat > /home/tester/native-pair-entry && chmod 700 /home/tester/native-pair-entry")
    # A fresh lab enrollment, not a customer controller-rotation implementation.
    check = ("import sqlite3;from pathlib import Path;p=Path('/var/lib/server-guardian-hardlinks/changes.sqlite3');"
             "d=sqlite3.connect(p) if p.exists() else None;"
             "assert d is None or not d.execute(\"select 1 from sqlite_master where name='control_changes'\").fetchone() "
             "or d.execute('select count(*) from control_changes').fetchone()[0]==0")
    command(other, target, "sudo python3 -c " + shlex.quote(check))
    command(other, target,
            "sudo mv /var/lib/server-guardian-hardlinks /var/lib/sg-native-pair-original-policy")
    pin = command(other, target,
                  "sudo /opt/server-guardian-hardlinks/sg-controls enroll /home/tester/native-head-public.json")
    send(lab, vm, pin.encode(), "cat > /home/tester/native-broker-pin.json")
    record("public-identities", dict(controller=json.loads(public), agent=json.loads(agent), broker_pin=json.loads(pin),
                                    controller_private_key="Generated inside Controller VM; never copied to host",
                                    agent_and_broker_private_keys="Generated inside Agent VM; never copied to host"))
    negative = '''import json,subprocess
from pathlib import Path
from uuid import uuid4
from sg00 import controller
from sg00.identity import identity_create,read_public
from sg00.security import RejectedRequest,request_new,verify_response
from server_guardian_core.models import RequestEnvelope
from server_guardian_core.canonical import canonical_json
agent=read_public(Path('/home/tester/native-arm-public.json'),'agent')
config=Path('/home/tester/native-audit.conf');known=Path('/home/tester/native-known-hosts')
state=Path('/home/tester/native-head');actual=subprocess.run;saved={}
def capture(argv,**kwargs):
 result=actual(argv,**kwargs);saved.update(argv=argv,payload=kwargs['input'],response=result.stdout);return result
controller.subprocess.run=capture
try:response=controller.exchange(config,known,state,agent)
finally:controller.subprocess.run=actual
replay=actual(saved['argv'],input=saved['payload'],capture_output=True,timeout=40)
assert replay.returncode==2 and b'Replay detected' in replay.stderr
request=RequestEnvelope.model_validate_json(saved['payload'],strict=True)
tampered=dict(response,agent_version='0.1.1')
try:verify_response(json.dumps(tampered).encode(),request,agent)
except RejectedRequest as error:assert str(error)=='Invalid agent signature'
else:raise AssertionError('Modified response accepted')
other=Path('/home/tester/native-other-controller-'+str(uuid4()));identity_create(other,'controller')
try:controller.exchange(config,known,other,agent)
except RejectedRequest:pass
else:raise AssertionError('Unknown Controller accepted')
unknown=actual(saved['argv'],input=canonical_json(request_new(other,agent)),capture_output=True,timeout=40)
assert unknown.returncode==2 and b'Unknown controller' in unknown.stderr
restricted=actual(['ssh','-F','/home/tester/native-broker.conf','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile=/home/tester/native-known-hosts','-o','GlobalKnownHostsFile=/dev/null','-o','BatchMode=yes','default','id'],input=b'',capture_output=True,timeout=40)
assert restricted.returncode==2 and b'uid=' not in restricted.stdout
print(json.dumps(dict(status='passed',replay_refused=True,replay_reason_verified=True,response_tamper_refused=True,signature_failure_reason_verified=True,unknown_controller_refused=True,unknown_controller_reason_verified=True,broker_key_cannot_run_arbitrary_command=True,accepted=response)))
'''
    record("native-authorization-negatives", native(negative))
    tunnel(matrix, arm, 19335)
    registry = dict(schema_version=1, targets=[dict(
        name="rocky-b", server_id=json.loads(agent)["id"], ssh_config="/home/tester/native-audit.conf",
        known_hosts="/home/tester/native-known-hosts", controller_state="/home/tester/native-head",
        agent_public="/home/tester/native-arm-public.json")])
    group = dict(name="native-rocky-pair", registry="/home/tester/native-targets.json",
                 checks=[dict(name="Synthetic API", type="http_json", target="http://10.0.2.2:19335/health/ready",
                              expect=dict(status="ready"))],
                 hardening={"rocky-b": dict(broker_pin="/home/tester/native-broker-pin.json",
                                            controller_state="/home/tester/native-head",
                                            ssh_config="/home/tester/native-broker.conf",
                                            known_hosts="/home/tester/native-known-hosts")})
    for name, value in [("targets", registry), ("group", group)]:
        send(lab, vm, json.dumps(value).encode(), "cat > /home/tester/native-" + name + ".json")
    prelude = ("import sys,json\nfrom pathlib import Path\nsys.path[:0]=[" + repr(tree) + ","
               + repr(tree + "/tools") + "]\nfrom operator_flow import Workflow\n"
               "f=Workflow(Path('/home/tester/native-operation'))\n")
    record("planned-and-applied", native(prelude +
           "f.initialize(Path('/home/tester/native-group.json'));p=f.plan('SG-03-KPTR');"
           "b=f.apply(p['plan_hash']);assert b['status']=='pending_reboot';print(json.dumps(b))"))
    matrix.api(arm, "native-controller-applied")
    other.down(target)
    other.up(target)
    tunnel(matrix, arm, 19335)
    record("verified-after-agent-boot", native(prelude +
           "b=f.verify();assert b['status']=='completed';print(json.dumps(b))"))
    lab.down(vm)
    lab.up(vm)
    audit = command(lab, vm, python +
                    " -m sg00.controller --state /home/tester/native-head "
                    "--ssh-config /home/tester/native-audit.conf --known-hosts /home/tester/native-known-hosts "
                    "--agent-public /home/tester/native-arm-public.json", timeout=90)
    record("signed-audit-after-controller-boot", json.loads(audit))
    record("recovery-requested", native(prelude + "print(json.dumps(f.recover(True)))"))
    other.down(target)
    other.up(target)
    tunnel(matrix, arm, 19335)
    record("restored-after-agent-boot", native(prelude +
           "b=f.verify();assert all(s['status']=='restored' for s in b['steps']);"
           "f.report();print(json.dumps(b))"))
    record("final-signed-audit", json.loads(command(lab, vm, python +
           " -m sg00.controller --state /home/tester/native-head "
           "--ssh-config /home/tester/native-audit.conf --known-hosts /home/tester/native-known-hosts "
           "--agent-public /home/tester/native-arm-public.json", timeout=90)))
    signed = json.loads(command(lab, vm, "cat /home/tester/native-operation/result.json"))
    record("native-operation-report", signed)
    command(other, target,
            "sudo test ! -e /etc/sysctl.d/zzzz-server-guardian-SG-03-KPTR.conf && "
            "sudo mv /var/lib/server-guardian-hardlinks /var/lib/sg-native-pair-completed && "
            "sudo mv /var/lib/sg-native-pair-original-policy /var/lib/server-guardian-hardlinks")
    for context in (head, arm):
        matrix.observe(context, "after-native-pair")
    matrix.rows.append(dict(scenario="native_two_vm_controller_agent", status="passed", control="SG-03-KPTR",
                            controller_private_key_generated_in_guest=True, distinct_machine_ids=True,
                            signed_audit=True, signed_privileged_plan_apply=True, controller_reboot=True,
                            agent_reboot=True, signed_cross_boot_rollback=True,
                            scope="Two Rocky QEMU guests through NAT/forwarded ports; fresh lab enrollment, not controller rotation"))
    matrix.save()
    for context in (head, arm):
        matrix.dispose(context)


def password(matrix):
    context = matrix.provision("password")
    matrix.install_api(context)
    lab, vm = context["lab"], context["vm"]
    source = "/home/tester/source-a/server-guardian"
    # The maintained probe is test tooling; its hash is recorded independently.
    helper = Path(__file__).with_name("rocky_password_acceptance.py")
    send(lab, vm, helper.read_bytes(), "cat > " + source + "/lab/rocky_password_acceptance.py")
    import hashlib
    (context["public"] / "password-probe-source.json").write_text(json.dumps(
        dict(sha256=hashlib.sha256(helper.read_bytes()).hexdigest()), indent=2))

    def step(module, action, label):
        data = json.loads(command(lab, vm, "cd " + source +
                                 " && sudo env PYTHONDONTWRITEBYTECODE=1 python3 -m lab." + module +
                                 " --lab " + action, timeout=240))
        (context["public"] / (label + ".json")).write_text(json.dumps(data, indent=2))

    step("rocky_password_acceptance", "baseline", "baseline-password")
    step("rocky_password_trial", "apply", "password-applied")
    step("rocky_password_acceptance", "enforced", "root-and-user-password-enforced")
    matrix.observe(context, "after-password-apply")
    lab.down(vm)
    lab.up(vm)
    step("rocky_password_trial", "verify", "password-persistence")
    step("rocky_password_acceptance", "enforced", "root-and-user-password-after-boot")
    matrix.observe(context, "after-password-boot")
    step("rocky_password_trial", "rollback", "password-rollback")
    lab.down(vm)
    lab.up(vm)
    step("rocky_password_trial", "verify-restored", "password-rollback-persisted")
    step("rocky_password_acceptance", "restored", "password-behavior-restored")
    step("rocky_password_acceptance", "cleanup", "password-test-account-removed")
    matrix.observe(context, "after-password-recovery")
    matrix.rows.append(dict(scenario="native_password_with_application", status="passed",
                            root_and_non_root_password_change=True, existing_credentials_preserved=True,
                            reboots=2, rollback=True, account_databases_restored=True,
                            production_authorized=False))
    matrix.save()
    matrix.dispose(context)
