from django.db import transaction

from core.exceptions import NotFoundException
from notifications.broadcast import broadcast_notification
from notifications.models import Notification
from notifications.serializers import NotificationSerializer


def notify(user_id, notification_type, title, message, metadata=None):
    notification = Notification.objects.create(
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        metadata=metadata or {},
    )
    payload = NotificationSerializer(notification).data
    transaction.on_commit(lambda uid=user_id, data=payload: broadcast_notification(uid, data))
    return payload


def list_notifications_queryset(user, unread_only=False):
    queryset = Notification.objects.filter(user=user)
    if unread_only:
        queryset = queryset.filter(is_read=False)
    return queryset


def get_unread_count(user_id):
    return Notification.objects.filter(user_id=user_id, is_read=False).count()


def mark_as_read(user, notification_id):
    updated = Notification.objects.filter(pk=notification_id, user=user).update(is_read=True)
    if not updated:
        raise NotFoundException('Notification not found.')
    notification = Notification.objects.get(pk=notification_id)
    return NotificationSerializer(notification).data


def mark_all_as_read(user):
    count = Notification.objects.filter(user=user, is_read=False).update(is_read=True)
    return {'marked_count': count}
