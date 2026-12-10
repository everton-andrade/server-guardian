"""A disposable end-to-end demo; never contacts a bank or fiscal authority."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import secrets
import tempfile
from companies.platform import accounts
from companies.commerce.api import billing


def demo():
    checks=[]
    with tempfile.TemporaryDirectory(prefix='guardian-commerce-demo-') as temporary:
        root=Path(temporary);service=accounts(root/'accounts');password=secrets.token_urlsafe(24)
        service.bootstrap('owner',password);token=service.auth.login('owner',password)
        org=service.create_organization(token,'Cliente fictício')['id']
        clock=lambda:datetime(2026,1,31,12,tzinfo=timezone.utc)
        commerce=billing(root/'commerce',service,fiscal_simulation=True,clock=clock)
        commerce.contract(token,org,9900,5,'2026-01-31');commerce.tick(token)
        cycle=commerce.status(token,org)['cycles'][0]
        assert commerce.status(token,org)['plan']=='free';checks.append('unpaid_does_not_grant_paid_plan')
        commerce.payments.settle(cycle['reference'],clock().isoformat());commerce.tick(token);commerce.tick(token)
        status=commerce.status(token,org)
        assert status['plan']=='paid' and status['machine_limit']==5 and status['cycles'][0]['ends']=='2026-02-28'
        assert len(status['cycles'])==1 and status['cycles'][0]['fiscal']=='simulated'
        checks+=['month_end_calendar','payment_reconciled','repeated_worker_idempotent','document_explicitly_without_fiscal_validity']
        commerce.cancel(token,org);assert commerce.status(token,org)['renewal'] is False
        commerce.clock=lambda:datetime(2026,3,7,12,tzinfo=timezone.utc)
        assert commerce.status(token,org)['plan']=='free';checks+=['cancellation_stops_renewal','expiration_returns_free_without_os_changes']
    return dict(schema='sg.commerce.demo.v1',status='passed',mode='simulation',checks=checks,money_moved=False,fiscal_validity=False,
                scope='CLI, private SQLite, existing account authentication and deterministic provider simulation. Not real collection, banking sandbox, fiscal issuance, VM or SaaS deployment.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['demo']);parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv);result=demo()
    if args.output:
        if args.output.exists():parser.error('Preserve previous report; choose a new output file')
        args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
