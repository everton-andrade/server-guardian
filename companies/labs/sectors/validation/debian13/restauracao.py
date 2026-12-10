"""Confere a restauração composta sem substituir journals originais."""
import base64
import hashlib
import json
from pathlib import Path
import sys


def read(path):
    return json.loads(Path(path).read_text())

def main(verify_restored):
    campaign=read("/var/lib/guardian-labs-campanha/etapas.json")
    states={e["step"]:e["status"] for e in campaign}
    access=read("/var/lib/sg-scap-access/journal.json")
    if states.get("acesso-firewall")!="restored" or access["phase"]!="restored":
        raise ValueError("Rollback do bloco de acesso pendente")
    created={}
    for step,folder in (("SSH-7408","sg-ubuntu-profile-trial"),("BANN-7130","sg-ubuntu-report-trial")):
        if states.get(step)=="restored":
            for record in read("/var/lib/"+folder+"/"+step+".json"):
                if not record["exists"]:
                    created[record["path"]]=hashlib.sha256(base64.b64decode(record["after"])).hexdigest()
    if states.get("sistema-rede")=="restored":
        network=read("/var/lib/sg-scap-block/journal.json")
        if network["phase"]!="restored":
            raise ValueError("Rollback do bloco de rede pendente")
        for record in network["files"]:
            if record["before"] is None and record["before_meta"] is None:
                created[record["path"]]=record["after"]
    composed=[]
    for record in access["files"]:
        path=record["path"]
        if path in created:
            if record["before"]!=created[path] or Path(path).is_symlink() or Path(path).exists():
                raise ValueError("Inconsistência entre os journals: "+path)
            # O arquivo existia entre dois blocos; sua origem no início da campanha era ausente.
            record.update(before=None,before_meta=None)
            composed.append(path)
    result=verify_restored(access)
    print(json.dumps(dict(result=result, arquivos_intermediarios=composed)))

if __name__=="__main__":
    sys.path.insert(0,"/opt/guardian-bench/server-guardian")
    from lab.scap_access_block_trial import verify_restored
    main(verify_restored)
