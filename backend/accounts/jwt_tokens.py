from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from uuid import uuid4

import jwt
from django.conf import settings
from pymongo.errors import DuplicateKeyError

from core.exceptions import AuthenticationException
from core.mongo import Collections, col, now_utc, parse_oid


def create_token_pair(user):
    now = now_utc()
    access_exp = now + timedelta(minutes=int(settings.JWT_ACCESS_TOKEN_MINUTES))
    refresh_exp = now + timedelta(days=int(settings.JWT_REFRESH_TOKEN_DAYS))

    base_claims = {
        'user_id': str(user.id),
        'role': user.role,
        'email': user.email,
        'iat': int(now.timestamp()),
    }

    access_payload = {
        **base_claims,
        'token_type': 'access',
        'jti': uuid4().hex,
        'exp': int(access_exp.timestamp()),
    }
    refresh_payload = {
        **base_claims,
        'token_type': 'refresh',
        'jti': uuid4().hex,
        'exp': int(refresh_exp.timestamp()),
    }

    secret = settings.JWT_SECRET
    return {
        'access': jwt.encode(access_payload, secret, algorithm='HS256'),
        'refresh': jwt.encode(refresh_payload, secret, algorithm='HS256'),
    }


def decode_token(raw_token, expected_type=None):
    try:
        payload = jwt.decode(raw_token, settings.JWT_SECRET, algorithms=['HS256'])
    except jwt.PyJWTError:
        raise AuthenticationException('Invalid or expired token.')

    if expected_type and payload.get('token_type') != expected_type:
        raise AuthenticationException('Invalid token type.')
    if not payload.get('user_id') or not payload.get('jti'):
        raise AuthenticationException('Malformed token payload.')
    return payload


def blacklist_refresh_token(payload):
    exp_ts = payload.get('exp')
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=dt_timezone.utc)
        if exp_ts
        else now_utc() + timedelta(days=int(settings.JWT_REFRESH_TOKEN_DAYS))
    )
    try:
        col(Collections.TOKEN_BLACKLIST).insert_one({
            'jti': payload['jti'],
            'user_id': parse_oid(payload['user_id']),
            'expires_at': expires_at,
            'blacklisted_at': now_utc(),
        })
        return True
    except DuplicateKeyError:
        return False
