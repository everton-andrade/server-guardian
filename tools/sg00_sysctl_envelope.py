"""Public discriminator for the SG03 read-only signed contract."""
from __future__ import annotations

PURPOSE = 'sg00.sysctl-read-authorization.v1'
OPERATION = 'SG03_SYSCTL_READ_V1'
FIELDS = frozenset({'schema', 'purpose', 'operation', 'parameter',
                    'request_id', 'execution_id', 'controller_id', 'server_id',
                    'issued_at', 'expires_at', 'nonce', 'signature'})
