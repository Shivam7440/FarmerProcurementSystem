from core.mongo import Collections, col, now_utc, parse_oid


def log_audit(actor, action, resource_type, resource_id, details=None):
    actor_oid = None
    actor_email = ''
    if actor and getattr(actor, 'is_authenticated', False):
        actor_oid = getattr(actor, '_id', None) or parse_oid(actor.id)
        actor_email = getattr(actor, 'email', '') or ''

    doc = {
        'actor_id': actor_oid,
        'actor_email': actor_email,
        'action': action,
        'resource_type': resource_type,
        'resource_id': str(resource_id),
        'details': details or {},
        'created_at': now_utc(),
    }
    res = col(Collections.AUDIT_LOGS).insert_one(doc)
    doc['_id'] = res.inserted_id
    return doc
