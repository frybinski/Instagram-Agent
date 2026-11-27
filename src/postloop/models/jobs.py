from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from postloop.db.base import Base


class WorkerHeartbeat(Base):
    """Liveness of the worker. Written and compared with the database clock on purpose: this is
    infrastructure, independent of the Clock port (a fake clock must not hide a dead worker)."""

    __tablename__ = "worker_heartbeat"

    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    last_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
