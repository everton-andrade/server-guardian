"""Explicit fiscal deployment blocker; never fabricates an authorized NFS-e."""
class NotConfigured:
    mode='not_configured'
    def issue(self,key,charge):
        return dict(status='blocked_configuration',reference=None,fiscal_validity=False,
                    reason='Issuer eligibility, municipal service/tax settings and provider require validation. Santo André/SP is not configured.')
