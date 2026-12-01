from core.models import AuditLog


def log_audit(actor, action, resource_type, resource_id, details=None):
    return AuditLog.objects.create(
        actor=actor if actor and getattr(actor, 'is_authenticated', False) else None,
        actor_email=getattr(actor, 'email', '') if actor else '',
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details or {},
    )
