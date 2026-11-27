import base64
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import Engine

from postloop.adapters.fake.state import State
from postloop.adapters.system_clock import SystemClock
from postloop.ports.types import Mail, SourceFile, SourceRef

START = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, engine: Engine) -> None:
        self.state = State(engine)

    def now(self) -> datetime:
        # Not set: follow real time, so limits and expiry work in a running demo. set() freezes it.
        v = self.state.get("clock")
        return datetime.fromisoformat(v) if v else SystemClock().now()

    def set(self, when: datetime) -> None:
        assert when.tzinfo is not None
        self.state.put("clock", when.astimezone(UTC).isoformat())

    def advance(self, delta: timedelta) -> None:
        self.set(self.now() + delta)


class FakeStorage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        # ".." anywhere: "ws/<mine>/../<theirs>/x" stays inside the root but leaves the workspace
        if key.startswith("/") or ".." in key.split("/"):
            raise ValueError("key escapes storage root")
        p = (self.root / key).resolve()
        if not p.is_relative_to(self.root.resolve()):
            raise ValueError("key escapes storage root")
        return p

    def put(self, key: str, data: bytes, content_type: str) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except OSError:  # missing, a folder, a name the file system refuses
            raise KeyError(key) from None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def signed_url(self, key: str, expires_in: timedelta) -> str:
        return f"/fake-files/{key}?expires_in={int(expires_in.total_seconds())}"


class FakeMailer:
    def __init__(self, engine: Engine) -> None:
        self.state = State(engine)

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        self.state.add("mail:", {"to": to, "subject": subject, "text": text, "html": html})

    @property
    def sent(self) -> list[Mail]:
        return [Mail(**v) for _, v in self.state.items("mail:")]


class FakeMediaSource:
    def __init__(self, engine: Engine) -> None:
        self.state = State(engine)

    def add(self, ref: SourceRef, file: SourceFile) -> None:
        self.state.put(
            f"source:{ref.kind}:{ref.ref}",
            {"data": base64.b64encode(file.data).decode(), "name": file.filename, "o": file.origin},
        )

    def fetch(self, ref: SourceRef) -> SourceFile:
        v = self.state.get(f"source:{ref.kind}:{ref.ref}")
        if v is None:
            raise KeyError(ref)
        return SourceFile(base64.b64decode(v["data"]), v["name"], v["o"])
