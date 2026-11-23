"""An audit baseline cannot be reused across boots or after artifact tampering."""
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest

from control_catalog import Catalog
from control_broker import request_new
from p2_execution_receipts import initialize_key, public_identity, _signed_document
from sg00.identity import identity_create
from modules.module_07.lynis_parser import parse_report


@pytest.mark.parametrize("corrupt", [None,"artifact","boot","score","source"])
def test_reused_baseline_requires_original_evidence_and_same_context(tmp_path,monkeypatch,corrupt):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/"lab"))
    from lynis_contribution import reuse_baseline
    controller=tmp_path/"controller"
    public=identity_create(controller,"controller")
    broker=tmp_path/"broker"
    broker.mkdir(mode=0o700)
    initialize_key(broker,require_root=False)
    pin=dict(public_identity(broker,require_root=False),server_id=str(uuid4()))
    boot=str(uuid4())
    control=Catalog().lookup("SG-03-DMESG")
    request=request_new(controller,pin,control,str(uuid4()),"rollback","a"*64,0)
    receipt=_signed_document(broker,dict(schema="sg.controls.receipt.v1",request=request,
        control=control.declaration,result=dict(phase="restored",value_before=1,value_after=0,backup=0,boot_id=boot)),
        require_root=False)
    previous=tmp_path/"previous"
    previous.mkdir()
    files={"report.dat":b"lynis_version=3.1.6\nhardening_index=66\n", "lynis.log":b"original audit log\n"}
    document=dict(server_id=pin["server_id"],source_sha256="b"*64,
                  lynis=parse_report(files["report.dat"]).to_dict(),
                  original_sha256={n:hashlib.sha256(data).hexdigest() for n,data in files.items()})
    for name,data in files.items(): (previous/("restored-"+name)).write_bytes(data)
    if corrupt=="artifact": (previous/"restored-report.dat").write_bytes(b"changed")
    if corrupt=="score": document["lynis"]["hardening_index"]=100
    if corrupt=="source": document["source_sha256"]="c"*64
    (previous/"restored.json").write_text(json.dumps(document))
    (previous/"rollback.json").write_text(json.dumps(receipt))
    output=tmp_path/"new"
    output.mkdir()
    initial=dict(result=dict(boot_id="another-boot" if corrupt=="boot" else boot))
    if corrupt:
        with pytest.raises(ValueError): reuse_baseline(previous,output,pin,initial,"b"*64,public)
    else:
        result=reuse_baseline(previous,output,pin,initial,"b"*64,public)
        assert result["lynis"]["hardening_index"]==66
        assert (output/"before-report.dat").read_bytes()==files["report.dat"]
