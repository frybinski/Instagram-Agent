"""Access keys of a workspace to outside services. Stored encrypted, never shown again (R5)."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import UserFacingError
from postloop.models import Connection, UsageLog
from postloop.ports import ModelGateway
from postloop.ports.types import Provider
from postloop.secrets import SecretBox


def get(db: Session, workspace_id: uuid.UUID, kind: str) -> Connection | None:
    return db.scalar(
        select(Connection).where(Connection.workspace_id == workspace_id, Connection.kind == kind)
    )


def _checked(models: ModelGateway, kind: Provider, secret: str) -> None:
    if not secret or not models.check_key(kind, secret).ok:
        raise UserFacingError(
            "provider.key.what", "provider.key.tried", "provider.key.todo", status=422
        )


def save_key(
    db: Session,
    models: ModelGateway,
    box: SecretBox,
    now: datetime,
    workspace_id: uuid.UUID,
    kind: Provider,
    secret: str,
    user_id: uuid.UUID,
) -> Connection:
    """Checks the key with the provider first; a key that does not work is not stored."""
    secret = secret.strip()
    encrypted = box.encrypt(secret)  # fails first if this server cannot encrypt
    _checked(models, kind, secret)
    conn = get(db, workspace_id, kind) or Connection(workspace_id=workspace_id, kind=kind)
    conn.secret_encrypted, conn.status, conn.last_checked_at = encrypted, "ok", now
    conn.secret_hint = secret[-4:] if len(secret) >= 12 else ""
    db.add(conn)
    db.flush()
    write_audit(
        db, workspace_id, "connection.saved", "connection", conn.id, user_id, {"kind": kind}
    )
    return conn


def recheck(
    db: Session, models: ModelGateway, box: SecretBox, now: datetime, workspace_id: uuid.UUID,
    kind: Provider,
) -> None:  # fmt: skip
    conn = get(db, workspace_id, kind)
    if conn is not None:
        ok = models.check_key(kind, box.decrypt(conn.secret_encrypted)).ok
        conn.status, conn.last_checked_at = ("ok" if ok else "invalid"), now


def remove(db: Session, workspace_id: uuid.UUID, kind: str, user_id: uuid.UUID) -> None:
    conn = get(db, workspace_id, kind)
    if conn is not None:
        write_audit(
            db, workspace_id, "connection.removed", "connection", conn.id, user_id, {"kind": kind}
        )
        db.delete(conn)


def spent_this_month(db: Session, workspace_id: uuid.UUID, now: datetime) -> Decimal:
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = db.scalar(
        select(func.coalesce(func.sum(UsageLog.cost_usd), 0)).where(
            UsageLog.workspace_id == workspace_id, UsageLog.created_at >= start
        )
    )
    return Decimal(total or 0)
