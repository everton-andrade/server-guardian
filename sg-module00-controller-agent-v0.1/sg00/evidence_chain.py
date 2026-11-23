"""Signed, persistent, append-only-by-API audit manifest chain (Module 00)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .identity import sign, verify

HASH_RE = re.compile(r'^[0-9a-f]{64}$')
GENESIS = '0' * 64


class ManifestError(ValueError):
    """Reject an invalid evidence manifest without including its contents."""


def encoded(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def append(state: Path, request_id: str, server_id: str,
           inventory: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Serialize competing writers, sign, and commit the next manifest atomically."""
    db_path = state / 'evidence-chain.sqlite3'
    if db_path.is_symlink():
        raise ManifestError('Unsafe manifest database path')
    # Private data stays outside /vagrant in the existing Agent state directory.
    connection = sqlite3.connect(str(db_path), timeout=15, isolation_level=None)
    db_path.chmod(0o600)
    try:
        connection.execute('PRAGMA busy_timeout=15000')
        connection.execute('PRAGMA journal_mode=DELETE')
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('CREATE TABLE IF NOT EXISTS manifests ('
                           'sequence INTEGER PRIMARY KEY, '
                           'manifest_hash TEXT UNIQUE NOT NULL, '
                           'manifest_json BLOB NOT NULL)')
        prior = connection.execute(
            'SELECT sequence, manifest_hash FROM manifests '
            'ORDER BY sequence DESC LIMIT 1').fetchone()
        sequence = int(prior[0]) + 1 if prior else 1
        previous_hash = str(prior[1]) if prior else GENESIS
        unsigned: dict[str, Any] = {
            'schema_version': 1,
            'sequence': sequence,
            'previous_hash': previous_hash,
            'request_id': request_id,
            'server_id': server_id,
            'inventory_sha256': digest(inventory),
            'created_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
        manifest = dict(unsigned, signature=sign(encoded(unsigned), state))
        manifest_hash = digest(manifest)
        connection.execute('INSERT INTO manifests VALUES (?, ?, ?)',
                           (sequence, manifest_hash, encoded(manifest)))
        connection.commit()
        return manifest, manifest_hash
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def check(manifest: object, manifest_hash: object, inventory: object,
          request_id: str, server_id: str,
          agent_public: dict[str, str]) -> dict[str, Any]:
    """Validate exact schema, manifest signature, content digest and binding."""
    fields = {'schema_version', 'sequence', 'previous_hash', 'request_id',
              'server_id', 'inventory_sha256', 'created_at', 'signature'}
    if not isinstance(manifest, dict) or set(manifest) != fields:
        raise ManifestError('Invalid manifest schema')
    if not isinstance(inventory, dict) or not isinstance(manifest_hash, str):
        raise ManifestError('Invalid evidence payload')
    if type(manifest['schema_version']) is not int or manifest['schema_version'] != 1:
        raise ManifestError('Unsupported manifest schema')
    if type(manifest['sequence']) is not int or manifest['sequence'] < 1:
        raise ManifestError('Invalid manifest sequence')
    if not all(isinstance(manifest[key], str) for key in fields - {'schema_version', 'sequence'}):
        raise ManifestError('Invalid manifest field type')
    if not HASH_RE.fullmatch(manifest['previous_hash']):
        raise ManifestError('Invalid manifest predecessor')
    if manifest['sequence'] == 1 and manifest['previous_hash'] != GENESIS:
        raise ManifestError('Invalid genesis anchor')
    if not HASH_RE.fullmatch(manifest['inventory_sha256']):
        raise ManifestError('Invalid inventory digest')
    if not HASH_RE.fullmatch(manifest_hash) or digest(manifest) != manifest_hash:
        raise ManifestError('Manifest hash mismatch')
    if manifest['inventory_sha256'] != digest(inventory):
        raise ManifestError('Evidence payload mismatch')
    if manifest['request_id'] != request_id or manifest['server_id'] != server_id:
        raise ManifestError('Manifest request binding mismatch')
    try:
        timestamp = datetime.fromisoformat(manifest['created_at'].replace('Z', '+00:00'))
        if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
            raise ValueError('Non-UTC timestamp')
    except ValueError as error:
        raise ManifestError('Invalid manifest timestamp') from error
    unsigned = {key: value for key, value in manifest.items() if key != 'signature'}
    if not verify(encoded(unsigned), manifest['signature'], agent_public):
        raise ManifestError('Invalid manifest signature')
    return manifest
