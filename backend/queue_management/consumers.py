import json

from bson import ObjectId
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from core.constants import Roles
from core.mongo import Collections, col, parse_oid
from queue_management.broadcast import slot_group_name
from queue_management.services import get_queue_status


class QueueConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.slot_id = str(self.scope['url_route']['kwargs']['slot_id'])
        self.group_name = slot_group_name(self.slot_id)
        user = self.scope.get('user')

        if user is None:
            await self.close(code=4401)
            return

        authorized = await self._is_authorized(user, self.slot_id)
        if not authorized:
            await self.close(code=4403)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        subprotocol = self.scope.get('accepted_subprotocol')
        await self.accept(subprotocol=subprotocol)

        snapshot = await self._get_queue_snapshot()
        if snapshot is not None:
            await self.send(text_data=json.dumps({
                'type': 'queue_updated',
                'data': snapshot,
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

    async def queue_updated(self, event):
        await self.send(text_data=json.dumps({
            'type': 'queue_updated',
            'data': event['data'],
        }))

    async def booking_called(self, event):
        await self.send(text_data=json.dumps({
            'type': 'booking_called',
            'data': event['data'],
        }))

    @database_sync_to_async
    def _is_authorized(self, user, slot_id):
        if not ObjectId.is_valid(slot_id):
            return False
        slot_oid = parse_oid(slot_id)
        slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
        if not slot:
            return False
        if user.role == Roles.ADMIN:
            return True
        if user.role == Roles.STAFF:
            if not getattr(user, 'staff_profile', None):
                return False
            return str(slot['centre_id']) in user.staff_profile.get('assigned_centre_ids', [])
        if user.role == Roles.FARMER:
            if not getattr(user, 'farmer_profile', None):
                return False
            farmer_oid = parse_oid(user.farmer_profile['id'])
            return col(Collections.BOOKINGS).find_one(
                {'slot_id': slot_oid, 'farmer_id': farmer_oid},
                {'_id': 1},
            ) is not None
        return False

    @database_sync_to_async
    def _get_queue_snapshot(self):
        return get_queue_status(self.slot_id)
