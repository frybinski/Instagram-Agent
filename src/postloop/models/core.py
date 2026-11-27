import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from postloop.db.base import Base, IdMixin, TimestampMixin, WorkspaceMixin


class Workspace(IdMixin, TimestampMixin, Base):
    __tablename__ = "workspace"

    name: Mapped[str] = mapped_column(String(200))
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Berlin")
    posts_per_week: Mapped[int] = mapped_column(default=3)
    preferred_days: Mapped[list[int]] = mapped_column(JSONB, default=list)  # 0 = Monday
    dry_run: Mapped[bool] = mapped_column(default=True)
    monthly_budget_usd: Mapped[float] = mapped_column(Numeric(10, 2), default=10)
    score_weights: Mapped[dict[str, Any] | None] = mapped_column(JSONB, default=None)
    import_weight: Mapped[float] = mapped_column(default=1.0)
    learn_carousels: Mapped[bool] = mapped_column(default=False)
    setup_state: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    model_preset_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_preset.id"), default=None
    )  # None = the default preset


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "user"  # no workspace_id: a person may belong to several workspaces

    email: Mapped[str] = mapped_column(String(320), unique=True)


class Membership(IdMixin, TimestampMixin, WorkspaceMixin, Base):
    __tablename__ = "membership"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id"),
        CheckConstraint("role IN ('owner', 'approver')", name="role"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))


class AuditLog(IdMixin, WorkspaceMixin, Base):
    __tablename__ = "audit_log"

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id"), default=None
    )  # None = system
    action: Mapped[str] = mapped_column(String(100))
    object_type: Mapped[str] = mapped_column(String(50))
    object_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), default=None)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    note: Mapped[str] = mapped_column(Text, default="")
