from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User


@database_sync_to_async
def _load_user(raw_token):
    try:
        token = AccessToken(raw_token)
        user_id = token['user_id']
        user = (
            User.objects.select_related('farmer_profile', 'staff_profile')
            .prefetch_related('staff_profile__assigned_centres')
            .filter(pk=user_id, is_active=True)
            .first()
        )
        return user
    except (TokenError, KeyError, ValueError):
        return None


def _extract_token(scope):
    query_string = scope.get('query_string', b'').decode()
    query_params = parse_qs(query_string)
    token = query_params.get('token', [None])[0]
    if token:
        return token, None

    subprotocols = scope.get('subprotocols') or []
    for index, proto in enumerate(subprotocols):
        if proto.lower() == 'bearer' and index + 1 < len(subprotocols):
            return subprotocols[index + 1], 'bearer'
        if proto.startswith('bearer.'):
            return proto.split('.', 1)[1], proto
    return None, None


class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        token, accepted_subprotocol = _extract_token(scope)
        scope['user'] = await _load_user(token) if token else None
        scope['accepted_subprotocol'] = accepted_subprotocol
        return await super().__call__(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    return JWTAuthMiddleware(inner)
