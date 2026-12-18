import base64
import hashlib
import os

from cryptography.fernet import Fernet
from flask import current_app


class EncryptionKeyUnavailable(RuntimeError):
    pass


def _fernet(purpose):
    configured_key = current_app.config.get('APP_ENCRYPTION_KEY') or os.getenv('APP_ENCRYPTION_KEY')
    if not configured_key:
        raise EncryptionKeyUnavailable('APP_ENCRYPTION_KEY is not configured.')
    try:
        decoded_key = base64.urlsafe_b64decode(configured_key.encode('ascii'))
    except (ValueError, UnicodeEncodeError) as error:
        raise EncryptionKeyUnavailable('APP_ENCRYPTION_KEY is invalid.') from error
    if len(decoded_key) != 32:
        raise EncryptionKeyUnavailable('APP_ENCRYPTION_KEY is invalid.')
    derived_key = hashlib.sha256(
        b'chioma-birthday-encryption\x00' + purpose.encode('utf-8') + b'\x00' + decoded_key
    ).digest()
    return Fernet(base64.urlsafe_b64encode(derived_key))


def encrypt_secret(value, purpose):
    return _fernet(purpose).encrypt(value.encode('utf-8')).decode('ascii')


def decrypt_secret(value, purpose):
    return _fernet(purpose).decrypt(value.encode('ascii')).decode('utf-8')
