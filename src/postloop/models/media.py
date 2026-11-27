import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from postloop.db.base import Base, IdMixin, TimestampMixin, WorkspaceMixin


class MediaSeries(IdMixin, TimestampMixin, WorkspaceMixin, Base):
    """Pictures that belong together and may form a carousel (assumption A1). The pictures point
    here through media_asset.series_id and series_position."""

    __tablename__ = "media_series"


class MediaAsset(IdMixin, TimestampMixin, WorkspaceMixin, Base):
    __tablename__ = "media_asset"
    __table_args__ = (
        UniqueConstraint("workspace_id", "sha256"),  # duplicates are detected per workspace
        CheckConstraint("source IN ('upload', 'drive', 'instagram')", name="source"),
        CheckConstraint("status IN ('processing', 'ready', 'failed')", name="status"),
    )

    sha256: Mapped[str] = mapped_column(String(64))  # of the original file
    original_filename: Mapped[str] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="processing")
    jpeg_key: Mapped[str | None] = mapped_column(String(200), default=None)
    thumb_key: Mapped[str | None] = mapped_column(String(200), default=None)
    width: Mapped[int | None] = mapped_column(default=None)
    height: Mapped[int | None] = mapped_column(default=None)
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_series.id", ondelete="SET NULL"), index=True, default=None
    )
    series_position: Mapped[int | None] = mapped_column(default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)  # from the tagger
    # Why tagging gave up: {"what", "tried", "todo"} text keys. Cleared by "detect again".
    # none_as_null: setting it back to None must store SQL NULL, not the JSON value null,
    # or "tag_error IS NULL" would never find the picture again.
    tag_error: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True), default=None)
    tag_attempts: Mapped[int] = mapped_column(default=0, server_default="0")  # failed in a row

    def key(self, name: str) -> str:
        """Storage key of one of this picture's files. Never a key without the workspace (R4).
        Needs the id, so flush the new row first."""
        if self.id is None or self.workspace_id is None:
            raise ValueError("flush the asset before building storage keys")
        return f"ws/{self.workspace_id}/assets/{self.id}/{name}"


class AssetTag(IdMixin, TimestampMixin, WorkspaceMixin, Base):
    """One feature of a picture. The row with origin 'human' wins over the one with 'model' (R9)."""

    __tablename__ = "asset_tag"
    __table_args__ = (
        UniqueConstraint("asset_id", "feature", "schema_version", "origin"),
        CheckConstraint("origin IN ('model', 'human')", name="origin"),
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_asset.id", ondelete="CASCADE"), index=True
    )
    feature: Mapped[str] = mapped_column(String(50))
    value: Mapped[str] = mapped_column(String(100))
    confidence: Mapped[float | None] = mapped_column(default=None)  # None for human rows
    origin: Mapped[str] = mapped_column(String(8))
    schema_version: Mapped[int]
