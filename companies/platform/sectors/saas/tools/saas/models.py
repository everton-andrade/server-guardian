"""Validation and public errors for the SaaS CLI contract."""
import re
from dataclasses import dataclass

ROLES = ('admin', 'operator', 'reader')


class SaaSError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def username(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', value):
        raise SaaSError('invalid_input', 'Use um nome de usuário de 1–64 letras, números, ponto, hífen ou sublinhado.')
    return value.lower()


def password(value):
    if not isinstance(value, str) or not 12 <= len(value) <= 1024 or not value.strip() or any(c in value for c in ('\x00', '\r', '\n')):
        raise SaaSError('invalid_input', 'A senha precisa ter entre 12 e 1024 caracteres, sem senha em branco, byte nulo ou quebra de linha.')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise SaaSError('invalid_input', 'Use uma senha com texto UTF-8 válido.') from None
    return value


def organization_name(value):
    if not isinstance(value, str):
        raise SaaSError('invalid_input', 'Nome da organização inválido.')
    value = value.strip()
    if not 1 <= len(value) <= 120 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise SaaSError('invalid_input', 'Use um nome de organização de 1–120 caracteres, sem caracteres de controle.')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise SaaSError('invalid_input', 'Use um nome com texto UTF-8 válido.') from None
    return value


def cursor(value, maximum):
    if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise SaaSError('invalid_input', 'Cursor inválido.')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise SaaSError('invalid_input', 'Cursor inválido.') from None
    return value


@dataclass(frozen=True)
class Principal:
    id: str
    name: str
    role: str
    organization_id: str | None


def denied():
    return SaaSError('not_found_or_forbidden', 'Recurso inexistente ou acesso não permitido.')


def authentication_failed():
    return SaaSError('authentication_failed', 'Credenciais inválidas, acesso desativado ou temporariamente bloqueado.')
