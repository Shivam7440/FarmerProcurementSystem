import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from django.core.asgi import get_asgi_application  # noqa: E402

from notifications.routing import websocket_urlpatterns as notification_ws_patterns  # noqa: E402
from queue_management.channels_auth import JWTAuthMiddlewareStack  # noqa: E402
from queue_management.routing import websocket_urlpatterns as queue_ws_patterns  # noqa: E402

django_asgi_app = get_asgi_application()

application = ProtocolTypeRouter({
    'http': django_asgi_app,
    'websocket': JWTAuthMiddlewareStack(
        URLRouter(queue_ws_patterns + notification_ws_patterns)
    ),
})
