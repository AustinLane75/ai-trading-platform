import uuid

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent


def record(db: Session, user_id: uuid.UUID | None, event: str, payload: dict) -> None:
    """Add an audit event to the current transaction (the caller commits)."""
    db.add(AuditEvent(user_id=user_id, event=event, payload=payload))
