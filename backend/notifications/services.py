from pymongo import DESCENDING

from core.exceptions import NotFoundException
from core.mongo import Collections, col, iso_dt, now_utc, parse_oid, str_id
from notifications.broadcast import broadcast_notification


def serialize_notification_doc(doc):
    return {
        'id': str_id(doc['_id']),
        'type': doc['type'],
        'title': doc['title'],
        'message': doc['message'],
        'is_read': bool(doc.get('is_read', False)),
        'metadata': doc.get('metadata', {}),
        'created_at': iso_dt(doc['created_at']),
    }


def serialize_notifications(docs):
    return [serialize_notification_doc(d) for d in docs]


def notify(user_id, notification_type, title, message, metadata=None):
    user_oid = parse_oid(user_id, field_name='user_id')
    now = now_utc()
    clean_meta = {k: (str(v) if hasattr(v, '__str__') and type(v).__name__ == 'ObjectId' else v) for k, v in (metadata or {}).items()}
    doc = {
        'user_id': user_oid,
        'type': notification_type,
        'title': title,
        'message': message,
        'is_read': False,
        'metadata': clean_meta,
        'created_at': now,
        'updated_at': now,
    }
    res = col(Collections.NOTIFICATIONS).insert_one(doc)
    doc['_id'] = res.inserted_id
    payload = serialize_notification_doc(doc)
    broadcast_notification(str(user_oid), payload)
    return payload


def list_notifications_query(user, unread_only=False):
    query = {'user_id': parse_oid(user.id)}
    if unread_only:
        query['is_read'] = False
    return col(Collections.NOTIFICATIONS), query, [('created_at', DESCENDING), ('_id', DESCENDING)], serialize_notifications


def get_unread_count(user_id):
    return col(Collections.NOTIFICATIONS).count_documents({'user_id': parse_oid(user_id), 'is_read': False})


def mark_as_read(user, notification_id):
    notif_oid = parse_oid(notification_id, not_found_message='Notification not found.')
    user_oid = parse_oid(user.id)
    doc = col(Collections.NOTIFICATIONS).find_one_and_update(
        {'_id': notif_oid, 'user_id': user_oid},
        {'$set': {'is_read': True, 'updated_at': now_utc()}},
        return_document=True,
    )
    if not doc:
        raise NotFoundException('Notification not found.')
    return serialize_notification_doc(doc)


def mark_all_as_read(user):
    res = col(Collections.NOTIFICATIONS).update_many(
        {'user_id': parse_oid(user.id), 'is_read': False},
        {'$set': {'is_read': True, 'updated_at': now_utc()}},
    )
    return {'marked_count': res.modified_count}
