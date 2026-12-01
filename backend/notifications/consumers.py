import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from notifications.broadcast import user_group_name
from notifications.services import get_unread_count


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get('user')
        if user is None:
            await self.close(code=4401)
            return

        self.user_id = user.id
        self.group_name = user_group_name(self.user_id)

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        subprotocol = self.scope.get('accepted_subprotocol')
        await self.accept(subprotocol=subprotocol)

        unread_count = await self._get_unread_count()
        await self.send(text_data=json.dumps({
            'type': 'notification_snapshot',
            'data': {'unread_count': unread_count},
        }))

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            message = json.loads(text_data)
        except json.JSONDecodeError:
            return
        if message.get('type') == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

    async def notification_created(self, event):
        await self.send(text_data=json.dumps({
            'type': 'notification_created',
            'data': event['data'],
        }))

    async def booking_called(self, event):
        await self.send(text_data=json.dumps({
            'type': 'booking_called',
            'data': event['data'],
        }))

    @database_sync_to_async
    def _get_unread_count(self):
        return get_unread_count(self.user_id)
