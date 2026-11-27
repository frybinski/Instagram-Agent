import uuid
from typing import Any

from sqlalchemy.orm import Session

from postloop.models.core import AuditLog


def write_audit(
    session: Session,
    workspace_id: uuid.UUID,
    action: str,
    object_type: str,
    object_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    note: str = "",
) -> AuditLog:
    """Append an audit entry in the caller's transaction. actor_user_id=None means the system."""
    row = AuditLog(
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        details=details or {},
        note=note,
    )
    session.add(row)
    session.flush()
    return row
