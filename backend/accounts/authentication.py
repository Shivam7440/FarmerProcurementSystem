from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from accounts.jwt_tokens import decode_token
from accounts.user import load_user_by_id
from core.exceptions import AuthenticationException


class ActiveJWTAuthentication(BaseAuthentication):
    keyword = 'Bearer'

    def authenticate(self, request):
        auth = get_authorization_header(request).split()
        if not auth:
            return None
        if auth[0].lower() != self.keyword.lower().encode():
            return None
        if len(auth) != 2:
            raise AuthenticationFailed('Invalid Authorization header format.', code='invalid_header')

        raw_token = auth[1].decode('utf-8')
        try:
            payload = decode_token(raw_token, expected_type='access')
        except AuthenticationException as exc:
            raise AuthenticationFailed(exc.message, code='token_not_valid')

        user = load_user_by_id(payload['user_id'])
        if not user:
            raise AuthenticationFailed('User not found.', code='user_not_found')
        if not user.is_active:
            raise AuthenticationFailed('This account has been deactivated.', code='user_inactive')
        return (user, payload)

    def authenticate_header(self, request):
        return 'Bearer realm="api"'
