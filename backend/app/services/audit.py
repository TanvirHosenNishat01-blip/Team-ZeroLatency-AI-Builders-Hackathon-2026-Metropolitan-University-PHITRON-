from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.context import request_id_var
from app.models.entities import AuditLog


def audit(db: Session, user_id: str | None, action: str, entity_type: str, entity_id: str | None, detail: dict) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=request_id_var.get(),
            detail=detail,
        )
    )
