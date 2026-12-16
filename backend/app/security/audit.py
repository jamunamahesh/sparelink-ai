from typing import Optional
from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: str | int,
    organization_id: Optional[int] = None,
    user_id: Optional[int] = None,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
