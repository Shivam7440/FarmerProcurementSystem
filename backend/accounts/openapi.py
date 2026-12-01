from drf_spectacular.extensions import OpenApiAuthenticationExtension


class ActiveJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'accounts.authentication.ActiveJWTAuthentication'
    name = 'BearerAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
        }
