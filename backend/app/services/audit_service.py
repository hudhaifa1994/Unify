import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.operations import AuditLog, Notification


def log_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    program_id: Optional[int] = None,
    summary: Optional[str] = None,
    before: Optional[Any] = None,
    after: Optional[Any] = None,
    actor: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_username=actor.username if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        program_id=program_id,
        summary=summary,
        before_json=json.dumps(before, default=str, ensure_ascii=False) if before is not None else None,
        after_json=json.dumps(after, default=str, ensure_ascii=False) if after is not None else None,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    user_id: int,
    category: str,
    title: str,
    message: str,
    severity: str = "info",
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    program_id: Optional[int] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        category=category,
        severity=severity,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        program_id=program_id,
    )
    db.add(notif)
    return notif
