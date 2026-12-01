import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def user_group_name(user_id):
    return f'user_notifications_{user_id}'


def broadcast_notification(user_id, payload):
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            user_group_name(user_id),
            {
                'type': 'notification_created',
                'data': payload,
            },
        )
    except Exception as exc:
        logger.warning('Notification broadcast skipped: %s', exc)
