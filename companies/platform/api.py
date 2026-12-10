"""Platform v1 port: existing authentication and authorization stay authoritative."""
CONTRACT='sg.company.platform.v1'


def accounts(state,**options):
    from tools.saas import SaaS
    return SaaS(state,**options)


def training(service):
    from tools.saas.training import Training
    return Training(service)


def controls():
    from control_catalog import Catalog
    return Catalog()
