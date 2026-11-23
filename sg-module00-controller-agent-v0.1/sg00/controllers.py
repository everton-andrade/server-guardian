"""Local-only Controller registry, revocation and Ed25519 key rotation.

Stage 7 preserves schema 1 and the Stage 6 enrollment command. All registry
mutations are serialized by an advisory file lock and written atomically.
"""
from __future__ import annotations

import argparse
import binascii
import fcntl
import json
import os
import stat
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import UUID

from .identity import read_public

REGISTRY = 'controllers.json'
MAX_REGISTRY_BYTES = 65536


class RegistryError(ValueError):
    """Invalid authorization registry or prohibited administrative action."""


def _validate(data: object) -> dict:
    if not isinstance(data, dict) or set(data) != {'schema', 'controllers'}:
        raise RegistryError('Invalid registry schema')
    if data['schema'] != 1 or not isinstance(data['controllers'], dict):
        raise RegistryError('Unsupported registry schema')
    if len(data['controllers']) > 64:
        raise RegistryError('Too many Controllers')
    for controller_id, record in data['controllers'].items():
        if not isinstance(controller_id, str) or not isinstance(record, dict):
            raise RegistryError('Invalid Controller entry')
        if set(record) not in ({'identity', 'permissions'},
                               {'identity', 'permissions', 'revoked'}):
            raise RegistryError('Invalid Controller entry')
        document = record['identity']
        if not isinstance(document, dict) or set(document) != {'id', 'role', 'public_key'}:
            raise RegistryError('Invalid Controller identity')
        if document['id'] != controller_id or document['role'] != 'controller':
            raise RegistryError('Controller ID mismatch')
        try:
            from base64 import b64decode
            UUID(controller_id)
            if len(b64decode(document['public_key'], validate=True)) != 32:
                raise ValueError('Wrong key size')
        except (TypeError, ValueError, binascii.Error, KeyError) as error:
            raise RegistryError('Invalid Controller key') from error
        if record['permissions'] not in ([], ['audit']):
            raise RegistryError('Unsupported Controller permissions')
        if 'revoked' in record and type(record['revoked']) is not bool:
            raise RegistryError('Invalid revocation status')
    return data


def _read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise RegistryError('Unsafe registry path')
    if path.stat().st_size > MAX_REGISTRY_BYTES:
        raise RegistryError('Registry too large')
    return path.read_bytes()


def load(state: Path) -> dict:
    path = state / REGISTRY
    if path.exists() or path.is_symlink():
        try:
            return _validate(json.loads(_read(path)))
        except (OSError, ValueError, TypeError) as error:
            raise RegistryError('Invalid Controller registry') from error
    legacy = read_public(state / 'controller.json', 'controller')
    return _validate({'schema': 1, 'controllers': {
        legacy['id']: {'identity': legacy, 'permissions': ['audit']},
    }})


def authorize(state: Path, controller_id: str, operation: str) -> dict[str, str]:
    record = load(state)['controllers'].get(controller_id)
    if record is None:
        raise RegistryError('Unknown controller')
    if record.get('revoked', False):
        raise RegistryError('Controller revoked')
    if operation not in record['permissions']:
        raise RegistryError('Controller permission denied')
    return record['identity']


@contextmanager
def _lock(state: Path) -> Iterator[None]:
    if state.is_symlink() or not state.is_dir():
        raise RegistryError('Invalid Agent state directory')
    lock_path = state / '.controllers.lock'
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise RegistryError('Invalid registry lock')
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _save_atomic(state: Path, data: dict) -> None:
    path = state / REGISTRY
    if path.is_symlink():
        raise RegistryError('Registry symlink rejected')
    if path.exists() and not stat.S_ISREG(path.stat().st_mode):
        raise RegistryError('Invalid registry file')
    output = (json.dumps(_validate(data), sort_keys=True, separators=(',', ':'))
              + '\n').encode('utf-8')
    if len(output) > MAX_REGISTRY_BYTES:
        raise RegistryError('Registry too large')
    fd, temp = tempfile.mkstemp(prefix='.controllers-', dir=state)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(output)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        dfd = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _audit(state: Path, action: str, controller_id: str) -> None:
    # Metadata only: never log private keys or public key material.
    record = {'timestamp': datetime.now(timezone.utc).isoformat(),
              'action': action, 'controller_id': controller_id}
    fd = os.open(state / 'controller-admin.jsonl',
                 os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise RegistryError('Invalid administrative audit file')
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'ab') as stream:
            stream.write((json.dumps(record, sort_keys=True) + '\n').encode())
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        raise



def enroll(state: Path, identity: dict[str, str], permissions: list[str]) -> None:
    with _lock(state):
        registry = load(state)
        records = registry['controllers']
        entry = {'identity': identity, 'permissions': permissions}
        _validate({'schema': 1, 'controllers': {identity['id']: entry}})
        if identity['id'] in records:
            if records[identity['id']] != entry:
                raise RegistryError('Existing Controller cannot be overwritten')
            return
        records[identity['id']] = entry
        _save_atomic(state, registry)
        _audit(state, 'enroll', identity['id'])


def revoke(state: Path, controller_id: str) -> None:
    UUID(controller_id)
    with _lock(state):
        registry = load(state)
        record = registry['controllers'].get(controller_id)
        if record is None:
            raise RegistryError('Unknown controller')
        if record.get('revoked', False):
            return
        record['revoked'] = True
        _save_atomic(state, registry)
        _audit(state, 'revoke', controller_id)


def rotate(state: Path, new_identity: dict[str, str]) -> None:
    with _lock(state):
        registry = load(state)
        records = registry['controllers']
        _validate({'schema': 1, 'controllers': {
            new_identity['id']: {'identity': new_identity, 'permissions': ['audit']},
        }})
        record = records.get(new_identity['id'])
        if record is None:
            raise RegistryError('Unknown controller')
        if record.get('revoked', False):
            raise RegistryError('Cannot rotate revoked Controller')
        if record['identity']['public_key'] == new_identity['public_key']:
            return
        record['identity'] = new_identity
        _save_atomic(state, registry)
        _audit(state, 'rotate', new_identity['id'])


def main() -> int:
    parser = argparse.ArgumentParser(description='Local Agent Controller governance')
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--public', type=Path)
    parser.add_argument('--permission', choices=('audit', 'none'))
    parser.add_argument('--action', choices=('enroll', 'revoke', 'rotate'), default='enroll')
    parser.add_argument('--controller-id')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == 'enroll' and args.public and args.permission and not args.controller_id:
            enroll(args.state, read_public(args.public, 'controller'),
                   ['audit'] if args.permission == 'audit' else [])
        elif args.action == 'revoke' and args.controller_id and not args.public and not args.permission:
            revoke(args.state, args.controller_id)
        elif args.action == 'rotate' and args.public and not args.controller_id and not args.permission:
            rotate(args.state, read_public(args.public, 'controller'))
        else:
            raise RegistryError('Invalid administrative arguments')
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(2, 'ERROR: Controller governance operation rejected\n')
    print(f'PASS: Controller {args.action} completed')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
