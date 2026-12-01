import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def slot_group_name(slot_id):
    return f'slot_queue_{slot_id}'


def broadcast_queue_update(slot_id, queue_payload):
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            slot_group_name(slot_id),
            {
                'type': 'queue_updated',
                'data': queue_payload,
            },
        )
    except Exception as exc:
        logger.warning('Queue update broadcast skipped: %s', exc)


def broadcast_booking_called(slot_id, user_id, called_payload):
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            slot_group_name(slot_id),
            {
                'type': 'booking_called',
                'data': called_payload,
            },
        )
        from notifications.broadcast import user_group_name
        async_to_sync(channel_layer.group_send)(
            user_group_name(user_id),
            {
                'type': 'booking_called',
                'data': called_payload,
            },
        )
    except Exception as exc:
        logger.warning('Booking called broadcast skipped: %s', exc)
