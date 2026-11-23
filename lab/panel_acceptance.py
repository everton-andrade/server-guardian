#!/usr/bin/env python3
"""Exercise authenticated Controller plan and approval routes over HTTP."""
import argparse
import http.client
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--port",type=int,default=8766)
    args=parser.parse_args()
    root=args.manifest.resolve().parent
    users=json.loads((root/"access/test-users.json").read_text())
    def request(method,path,fields=None,cookie=None):
        conn=http.client.HTTPConnection("127.0.0.1",args.port,timeout=15)
        headers={"Content-Type":"application/x-www-form-urlencoded"}
        if cookie:
            headers["Cookie"]=cookie
        conn.request(method,path,urlencode(fields) if fields is not None else None,headers)
        response=conn.getresponse()
        result=response.status,dict(response.getheaders()),response.read().decode()
        conn.close()
        return result
    assert request("GET","/")[0]==303
    cookies={}
    for role in ("reader","operator"):
        response=request("POST","/login",dict(username=role,password=users[role]))
        assert response[0]==303
        cookies[role]=response[1]["Set-Cookie"]
    cookie=cookies["operator"]
    page=request("GET","/",cookie=cookie)[2]
    token=re.search('name="token" value="([^"]+)"',page)[1]
    assert "Preparar plano" in page and "Auditar amostra" in page
    old_links=set(re.findall("/0/plan/([0-9a-f]{64})",page))
    assert request("POST","/0/plan",dict(token=token,control="SG-03-HARDLINKS"),cookie)[0]==303
    deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        page=request("GET","/",cookie=cookie)[2]
        match=re.search('/0/plan/([0-9a-f]{64})',page)
        if match and match[1] not in old_links:
            break
        time.sleep(1)
    else:
        raise RuntimeError("Plan preparation timed out")
    sha=match[1]
    preview=request("GET","/0/plan/"+sha,cookie=cookie)
    assert preview[0]==200 and "Aprovar lote com piloto" in preview[2]
    reader=cookies["reader"]
    readerpage=request("GET","/",cookie=reader)[2]
    reader_token=re.search('name="token" value="([^"]+)"',readerpage)[1]
    assert "Aprovar lote com piloto" not in request("GET","/0/plan/"+sha,cookie=reader)[2]
    assert request("POST","/0/approve",dict(token=reader_token,plan_hash=sha),reader)[0]==403
    assert request("POST","/0/approve",dict(token=token,plan_hash=sha),cookie)[0]==303
    deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        doc=json.loads(request("GET","/0/json",cookie=cookie)[2])
        matching=[r for r in doc["hardening_runs"] if r["plan"]["plan_hash"]==sha]
        if matching and matching[0]["status"]!="running":
            break
        time.sleep(1)
    else:
        raise RuntimeError("Batch execution timed out")
    batch=matching[0]
    assert batch["status"]=="completed" and batch["actor"]=="operator"
    assert all(s["status"]=="verified" for s in batch["steps"])
    if all(t["initial"]["result"]["value_after"]==batch["plan"]["control"]["desired"] for t in batch["plan"]["targets"]):
        assert all(s["detail"]["already_compliant"] for s in batch["steps"])
    assert request("POST","/0/reconcile",dict(token=reader_token,batch=batch["id"]),reader)[0]==403
    for role,token in (("operator",token),("reader",reader_token)):
        assert request("POST","/logout",dict(token=token),cookies[role])[0]==303
    output=root/"results"/("panel-"+str(uuid4()))
    output.mkdir(mode=0o700)
    (output/"panel.json").write_text(json.dumps(dict(login="passed",catalog="passed",
        reader_approval="denied",reader_reconciliation="denied",batch=batch),indent=2))
    print("PASS plan review, operator approval, reader restrictions and logout",flush=True)
    print(output,flush=True)


if __name__=="__main__":
    main()
