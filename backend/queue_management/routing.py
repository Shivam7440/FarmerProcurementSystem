from django.urls import re_path

from queue_management.consumers import QueueConsumer

websocket_urlpatterns = [
    re_path(r'^ws/v1/queue/(?P<slot_id>[A-Za-z0-9_-]+)/$', QueueConsumer.as_asgi()),
    re_path(r'^ws/queue/(?P<slot_id>[A-Za-z0-9_-]+)/$', QueueConsumer.as_asgi()),
]
