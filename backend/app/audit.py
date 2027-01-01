from sqlalchemy.orm import Session

from . import clock
from .models import AuditLog, User


def audit(db: Session, actor: User | None, action: str, entity: str, entity_id: int, detail: dict | None = None) -> None:
    """Kept for ever and never editable, so never put a name, phone number or address in `detail`."""
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None, action=action, entity=entity, entity_id=entity_id, detail=detail or {}, at=clock.now()
        )
    )
