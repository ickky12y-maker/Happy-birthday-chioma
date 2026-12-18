import hashlib
import hmac
import secrets

from .encryption import encrypt_secret


EXPERIENCE_KINDS = ('private', 'public', 'waiting', 'family')


def hash_share_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def token_matches(share, token):
    if not share or not share.enabled or not share.token_hash or not token:
        return False
    return hmac.compare_digest(share.token_hash, hash_share_token(token))


def rotate_share_token(share):
    token = secrets.token_urlsafe(32)
    share.token_hash = hash_share_token(token)
    share.token_encrypted = encrypt_secret(token, 'experience-share-token')
    share.enabled = True
    return token
