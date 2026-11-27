from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from postloop.db.base import Base, IdMixin, TimestampMixin, WorkspaceMixin

KINDS = ("anthropic", "openai", "google", "openrouter", "instagram", "drive")


class Connection(IdMixin, TimestampMixin, WorkspaceMixin, Base):
    """A workspace's access to an outside service. The secret is stored encrypted only (R5)."""

    __tablename__ = "connection"
    __table_args__ = (
        UniqueConstraint("workspace_id", "kind"),
        CheckConstraint("kind IN (" + ", ".join(f"'{k}'" for k in KINDS) + ")", name="kind"),
        CheckConstraint("status IN ('ok', 'invalid', 'expired')", name="status"),
        # An outside account belongs to one workspace only (M2-02).
        Index(
            "uq_connection_kind_external_id",
            "kind",
            "external_id",
            unique=True,
            postgresql_where=text("external_id IS NOT NULL"),
        ),
    )

    kind: Mapped[str] = mapped_column(String(16))
    secret_encrypted: Mapped[str] = mapped_column(Text)
    secret_hint: Mapped[str] = mapped_column(String(8))  # last characters, for "ends in ..."
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # The account on the other side, where there is one (Instagram): its ID, name and picture.
    external_id: Mapped[str | None] = mapped_column(String(64), default=None)
    display_name: Mapped[str | None] = mapped_column(String(100), default=None)
    picture_key: Mapped[str | None] = mapped_column(Text, default=None)


class ModelPreset(IdMixin, TimestampMixin, Base):
    """Per role an ordered list of candidates {provider, model, family}; the first usable wins."""

    __tablename__ = "model_preset"  # shared by all workspaces

    name: Mapped[str] = mapped_column(String(50), unique=True)
    roles: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ModelPrice(IdMixin, TimestampMixin, Base):
    """USD per million tokens, for providers that do not report costs themselves."""

    __tablename__ = "model_price"  # shared by all workspaces
    __table_args__ = (UniqueConstraint("provider", "model"),)

    provider: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(100))
    input_usd_per_mtok: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    output_usd_per_mtok: Mapped[Decimal] = mapped_column(Numeric(12, 4))


class UsageLog(IdMixin, WorkspaceMixin, Base):
    """One row per model call, written by the gateway right after the call (R15)."""

    __tablename__ = "usage_log"
    __table_args__ = (
        CheckConstraint("role IN ('tagger', 'writer', 'judge')", name="role"),
        CheckConstraint("cost_usd >= 0", name="cost"),
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # Clock
    role: Mapped[str] = mapped_column(String(16))
    provider: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(50))
    input_tokens: Mapped[int | None] = mapped_column(default=None)  # None: the call failed
    output_tokens: Mapped[int | None] = mapped_column(default=None)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))  # None: unknown
    ok: Mapped[bool] = mapped_column(default=True)
    detail: Mapped[str] = mapped_column(Text, default="")
