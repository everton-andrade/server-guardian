"""Commerce v1 port; license authenticity is not operational authorization."""
CONTRACT='sg.company.commerce.v1'


def verify_license(document,trusted_keys):
    from modules.module_08 import verify_license as verify
    return verify(document,trusted_keys)


def billing(state,accounts,*,fiscal_simulation=False,clock=None):
    """Test-only billing port. Payment and fiscal live modes deliberately unavailable."""
    from .sectors.billing.store import Store
    from .sectors.billing.providers import Sandbox
    from .sectors.billing.service import Billing
    from .sectors.invoicing.fiscal import NotConfigured
    sandbox=Sandbox(Store(state))
    return Billing(state,accounts,sandbox,sandbox if fiscal_simulation else NotConfigured(),clock)
