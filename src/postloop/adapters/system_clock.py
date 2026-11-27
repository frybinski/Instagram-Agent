from datetime import UTC, datetime


class SystemClock:
    """The only place allowed to read the system time (R12)."""

    def now(self) -> datetime:
        return datetime.now(UTC)
