#!/usr/bin/env python3
"""Measure a contributed control on disposable VMs without lowering their baseline."""
import argparse
import hashlib
import html
import io
import json
import shlex
import subprocess
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tools"), str(ROOT/"sg-module00-controller-agent-v0.1")]
from control_catalog import Catalog, digest
from control_broker import verify_receipt
from controls_cli import remote
from modules.module_07.benchmark import compare_audits
from modules.module_07.lynis_parser import parse_report
from sg00.identity import read_public
from manage import Lab


def source_archive(source):
    buffer = io.BytesIO()
    hashes = {}
    with tarfile.open(fileobj=buffer, mode="w:gz", dereference=True) as archive:
        for path in sorted(source.rglob("*")):
            name = path.relative_to(source).as_posix()
            if ".git" in path.relative_to(source).parts:
                continue
            if path.is_symlink() and (not path.resolve().is_relative_to(source) or not path.is_file()):
                raise ValueError("Link da fonte Lynis fora da árvore ou para diretório")
            if path.is_file():
                hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
                archive.add(path, arcname=name)
    if not {"lynis", "default.prf", "LICENSE"} <= hashes.keys():
        raise ValueError("Fonte incompleta do Lynis")
    return buffer.getvalue(), digest(hashes), hashes


def reuse_baseline(previous, folder, pin, initial, source_hash, controller, label="restored"):
    """Reuse a prior full audit only with intact files, recovery, same source and boot."""
    document=json.loads((previous/(label+".json")).read_text())
    signed=json.loads((previous/"rollback.json").read_text())
    recovery=verify_receipt(signed,pin,controller)
    if signed["request"]["operation"] != "rollback" or recovery["phase"] not in ("restored","compliant"):
        raise ValueError("A rodada anterior não comprova restauração")
    if (document["server_id"] != pin["server_id"] or document["source_sha256"] != source_hash
            or recovery["boot_id"] != initial["result"]["boot_id"]):
        raise ValueError("A baseline reutilizada pertence a outro servidor, fonte ou boot")
    for name in ("report.dat","lynis.log"):
        data=(previous/(label+"-"+name)).read_bytes()
        if hashlib.sha256(data).hexdigest() != document["original_sha256"][name]:
            raise ValueError("Artefato da baseline reutilizada foi adulterado")
        (folder/("before-"+name)).write_bytes(data)
    if parse_report((folder/"before-report.dat").read_bytes()).to_dict() != document["lynis"]:
        raise ValueError("Baseline normalizada difere do relatório original")
    document["reused_from"]=str(previous)
    (folder/"before.json").write_text(json.dumps(document,indent=2))
    return document


def measure(lab, vm, controls, source, source_hash, output, baseline_run=None, audit_restored=True, baseline_label="restored"):
    folder = output/vm["name"]
    folder.mkdir(mode=0o700)
    controller = Path(lab.config["controller"])
    controller_public=read_public(controller/"identity.json","controller")
    pin = json.loads(Path(vm["broker_pin"]).read_text())
    target = dict(ssh_config=str(Path(lab.config["audit_controller"]).parent/(vm["name"]+".conf")),
                  known_hosts=lab.config["known_hosts"])
    plan_hash = digest(dict(run=output.name, controls=[c.hash for c in controls]))
    entries=[]
    for control in controls:
        tx=str(uuid4())
        initial=remote(target,controller,pin,control,tx,"status",plan_hash,"any")
        entries.append(dict(control=control, tx=tx, initial=initial,
                            original=initial["result"]["value_after"]))
        (folder/(control.id+"-initial.json")).write_text(json.dumps(initial,indent=2))
    base = "/opt/sg-lynis-lab/"+source_hash
    # Every file is supplied by the maintainer; a contribution never runs a shell payload.
    command = ["ssh", "-F", "/dev/null", "-p", str(vm["port"]), "-i", lab.config["ssh_key"],
               "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "GlobalKnownHostsFile=/dev/null",
               "-o", "UserKnownHostsFile="+lab.config["known_hosts"], vm["user"]+"@127.0.0.1"]
    subprocess.run(command+["sudo mkdir -p "+base+"; sudo tar xzf - -C "+base+"; sudo chown -R root:root "+base],
                   input=source, check=True, capture_output=True, timeout=60)
    guest = "/var/tmp/sg-lynis-"+str(uuid4())
    lab.ssh(vm, "sudo mkdir -m 700 "+guest)

    def audit(label):
        directory = guest+"/"+label
        invocation = ("sudo mkdir -m 700 "+directory+" && cd "+base+
                      " && sudo sh ./lynis audit system --quick --quiet --no-colors --profile "+base+
                      "/default.prf --logfile "+directory+"/lynis.log --report-file "+directory+"/report.dat")
        result = lab.ssh(vm, invocation, check=False, timeout=900)
        (folder/(label+"-console.txt")).write_text(result.stdout+result.stderr)
        if result.returncode:
            raise RuntimeError(f"{vm['name']}: Lynis {label} terminou com código {result.returncode}")
        artifacts = {}
        for name in ("report.dat", "lynis.log"):
            data = subprocess.run(command+["sudo cat "+shlex.quote(directory+"/"+name)],
                                  check=True, capture_output=True, timeout=60).stdout
            (folder/(label+"-"+name)).write_bytes(data)
            artifacts[name] = hashlib.sha256(data).hexdigest()
        parsed = parse_report((folder/(label+"-report.dat")).read_bytes())
        if parsed.problems:
            raise ValueError("Relatório Lynis incompleto: "+str(parsed.problems))
        document = dict(server_id=pin["server_id"], lynis=parsed.to_dict(),
                        source_sha256=source_hash, original_sha256=artifacts)
        (folder/(label+".json")).write_text(json.dumps(document, indent=2))
        print(vm["name"], label, "Lynis index", parsed.hardening_index, flush=True)
        return document

    before = (reuse_baseline(baseline_run/vm["name"],folder,pin,entries[0]["initial"],source_hash,controller_public,baseline_label)
              if baseline_run else audit("before"))
    attempted=[]
    try:
        for entry in entries:
            attempted.append(entry)
            receipt = remote(target, controller, pin, entry["control"], entry["tx"], "apply", plan_hash, entry["original"])
            (folder/(entry["control"].id+"-apply.json")).write_text(json.dumps(receipt, indent=2))
        after = audit("after")
    finally:
        # Also attempt recovery if an apply reply was lost after the mutation.
        failures=[]
        for entry in reversed(attempted):
            try:
                receipt = remote(target, controller, pin, entry["control"], entry["tx"], "rollback", plan_hash, entry["original"])
                verify_receipt(receipt, pin, controller_public)
                (folder/(entry["control"].id+"-rollback.json")).write_text(json.dumps(receipt, indent=2))
                (folder/"rollback.json").write_text(json.dumps(receipt,indent=2))
                if receipt["result"]["value_after"] != entry["original"]:
                    raise RuntimeError("Restauração não confirmou o valor inicial")
            except Exception as exc:
                print(vm["name"], "RECUPERAÇÃO REQUER INSPEÇÃO", entry["tx"], flush=True)
                failures.append(str(exc))
        if failures:
            raise RuntimeError("Falha ao restaurar: "+"; ".join(failures))
    restored = audit("restored") if audit_restored else None
    result = dict(machine=vm["name"], controls=[c.declaration for c in controls],
                  initial_values={e["control"].id:e["original"] for e in entries},
                  platform=entries[0]["initial"]["result"]["platform"],
                  comparison=compare_audits(before, after),
                  recovery_comparison=compare_audits(before, restored) if restored else None,
                  values_restored=True,
                  before=before, after=after, restored=restored,
                  evidence="raw Lynis files over pinned laboratory SSH; control receipts signed by enrolled broker",
                  limitations=["Auditor files have hashes, not a broker execution attestation",
                               "Runtime only; no persistent sysctl configuration changed",
                               "A higher score does not prove application compatibility"])
    (folder/"result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def report(results, output, controls, source_hash):
    document = dict(schema="sg.lab.lynis-contribution.v2", controls=[c.declaration for c in controls],
                    lynis_source_sha256=source_hash, machines=results)
    (output/"comparison.json").write_text(json.dumps(document, ensure_ascii=False, indent=2))
    rows = []
    for result in results:
        comparison = result["comparison"]
        recovery=result["recovery_comparison"]
        cells = [result["machine"], result["platform"]["PRETTY_NAME"],
                 "; ".join(f"{key}: {value}" for key,value in result["initial_values"].items()),
                 "; ".join(f"{c.id}: {c.desired}" for c in controls), comparison["hardening_index_before"], comparison["hardening_index_after"],
                 comparison["hardening_index_delta"], recovery["hardening_index_after"] if recovery else "Valores restaurados; índice não auditado",
                 comparison["regression_status"]]
        rows.append("<tr>"+"".join("<td>"+html.escape(str(c))+"</td>" for c in cells)+"</tr>")
    (output/"comparison.html").write_text(
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Contribuição e Lynis</title>'
        '<style>body{font:16px system-ui;margin:2rem;max-width:1100px}table{border-collapse:collapse}'
        'td,th{padding:.65rem;border:1px solid #aaa;text-align:left}</style>'
        '<h1>Contribuições '+html.escape(", ".join(c.id for c in controls))+'</h1>'
        '<ul>'+''.join('<li>'+html.escape(c.id+": "+c.declaration["rationale"])+"</li>" for c in controls)+'</ul>'
        '<p>Baseline nativa preservada. Mesma versão e perfil Lynis. Valores restaurados com recibos assinados. '
        'Quando a auditoria após rollback não foi executada, a tabela informa explicitamente. '
        'Uma baseline reutilizada é identificada no JSON e validada por hashes, identidade e boot.</p>'
        '<table><tr><th>VM</th><th>Sistema</th><th>Valor inicial</th><th>Aplicado</th><th>Índice antes</th>'
        '<th>Índice após</th><th>Δ</th><th>Após rollback</th><th>Alertas/cobertura</th></tr>'+
        ''.join(rows)+'</table><p>O índice inteiro pode permanecer igual por arredondamento ou conformidade prévia. '
        'NOT_DETECTED considera somente novos avisos e perda de cobertura; não prova ausência de falhas.</p>'
        '<p>Arquivos originais do Lynis têm hashes e foram obtidos por SSH fixado ao laboratório. '
        'Não são recibos de execução assinados pelo broker. As operações do controle possuem recibos assinados. '
        'O ajuste é de runtime. As dependências das aplicações descritas acima precisam de avaliação específica.</p>'
        '<p><a href="comparison.json">Dados completos em JSON</a></p></html>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--lynis-source", required=True, type=Path)
    parser.add_argument("--control", required=True, action="append")
    parser.add_argument("--baseline-run",type=Path,help="Reutilizar auditoria integral após rollback da rodada anterior, no mesmo boot")
    parser.add_argument("--baseline-label",choices=("before","restored"),default="restored")
    parser.add_argument("--skip-restored-audit",action="store_true",help="Restaurar e verificar os valores sem repetir auditoria integral")
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    if len(set(args.control)) != len(args.control):
        parser.error("Controle repetido")
    controls = [Catalog().lookup(cid) for cid in args.control]
    source, source_hash, hashes = source_archive(args.lynis_source.resolve())
    output = lab.root/"results"/("lynis-contribution-"+str(uuid4()))
    output.mkdir(mode=0o700, parents=True)
    (output/"source-hashes.json").write_text(json.dumps(hashes, indent=2))
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(measure, lab, vm, controls, source, source_hash, output,
                               args.baseline_run,not args.skip_restored_audit,args.baseline_label)
                   for vm in lab.config["vms"]]
        results = [future.result() for future in futures]
    report(results, output, controls, source_hash)
    print(output, flush=True)


if __name__ == "__main__":
    main()
