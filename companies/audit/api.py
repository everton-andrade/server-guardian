"""Audit v1 port: verification only; no apply or rollback entry points."""
CONTRACT='sg.company.audit.v1'


def verify_control_receipt(receipt,pin,controller,request):
    from control_broker import verify_receipt
    return verify_receipt(receipt,pin,controller,request)


def local_inventory():
    from modules.module_02.inventory import collect_inventory
    return collect_inventory()
