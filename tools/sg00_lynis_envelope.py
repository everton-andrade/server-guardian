"""Public Lynis protocol discriminators; no privileged dependencies or secrets."""
from __future__ import annotations

PURPOSE = 'sg00.lynis-authorization.v1'
FIELDS = frozenset({
    'schema', 'purpose', 'request_id', 'controller_id', 'server_id',
    'operation', 'execution_id', 'approved_install', 'issued_at',
    'expires_at', 'nonce', 'signature',
})
ARTIFACT_FIELDS = frozenset({'artifact_name', 'chunk_index', 'expected_sha256', 'expected_size'})
OPERATIONS = frozenset({
    'audit.lynis.inspect', 'package.install.lynis', 'audit.lynis.run',
    'audit.lynis.artifact.manifest', 'audit.lynis.artifact.chunk',
})
