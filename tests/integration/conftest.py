import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session

from postloop.models import Membership, User, Workspace

TEST_DB = os.environ["DATABASE_URL"]  # set in tests/conftest.py


def alembic_config(conn: Connection | None = None) -> Config:
    cfg = Config("alembic.ini")
    if conn is not None:
        cfg.attributes["connection"] = conn
    return cfg


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Test database, migrated once per run."""
    eng = create_engine(TEST_DB)
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    with eng.begin() as c:
        command.upgrade(alembic_config(c), "head")
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """One rolled-back transaction per test."""
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(conn, join_transaction_mode="create_savepoint") as s:
            yield s
        outer.rollback()


def make_workspace(db: Session, name: str = "Testshop") -> Workspace:
    ws = Workspace(name=name)
    db.add(ws)
    db.flush()
    return ws


def make_user(db: Session, email: str, ws: Workspace | None = None, role: str = "owner") -> User:
    u = User(email=email)
    db.add(u)
    db.flush()
    if ws:
        db.add(Membership(workspace_id=ws.id, user_id=u.id, role=role))
        db.flush()
    return u


# --- web helpers -----------------------------------------------------------------------------
import io  # noqa: E402
import re  # noqa: E402
from collections.abc import Callable  # noqa: E402
from pathlib import Path  # noqa: E402

import httpx2  # noqa: E402  (what Starlette's TestClient speaks once it is installed)
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from postloop.adapters.fake.basics import FakeClock, FakeMailer, FakeStorage  # noqa: E402
from postloop.adapters.fake.state import State  # noqa: E402
from postloop.config import Settings  # noqa: E402
from postloop.main import create_app  # noqa: E402
from postloop.wiring import build_ports  # noqa: E402


def _wipe(engine: Engine) -> None:
    State(engine).clear()
    with engine.begin() as c:
        c.execute(
            text('TRUNCATE session, login_token, audit_log, membership, workspace, "user" CASCADE')
        )


def picture(colour: object = "red", size: tuple[int, int] = (400, 400), fmt: str = "JPEG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, fmt)  # type: ignore[arg-type]
    return out.getvalue()


def test_app(engine: Engine, storage_dir: Path, base_url: str = "http://testserver") -> FastAPI:
    """The app with stand-ins; stored files go to a temp dir, not the developer's .fake-storage."""
    settings = Settings(fake_mode=True, public_base_url=base_url)
    app = create_app(settings, engine)
    app.state.ports = build_ports(settings, engine)
    app.state.ports.storage = FakeStorage(storage_dir)
    return app


test_app.__test__ = False  # type: ignore[attr-defined]  # a helper, not a test


@pytest.fixture
def app_factory(engine: Engine, tmp_path: Path) -> Iterator[Callable[[], TestClient]]:
    """Returns a function making independent browsers (clients with their own cookies)."""
    _wipe(engine)
    app = test_app(engine, tmp_path)

    def make() -> TestClient:
        return TestClient(app, follow_redirects=False)

    yield make
    _wipe(engine)


class Browser:
    def __init__(self, client: TestClient, engine: Engine) -> None:
        self.c, self.engine = client, engine
        client.get("/login")  # gets the CSRF cookie

    def post(self, path: str, **data: str) -> httpx2.Response:
        r: httpx2.Response = self.c.post(path, data={"csrf_token": self.c.cookies["csrf"], **data})
        return r

    def upload(self, *files: tuple[str, bytes], **data: str) -> httpx2.Response:
        r: httpx2.Response = self.c.post(
            "/media",
            data={"csrf_token": self.c.cookies["csrf"], **data},
            files=[("files", (name, content, "image/jpeg")) for name, content in files],
        )
        return r

    def login(self, email: str) -> None:
        self.post("/login", email=email)
        mail = [m for m in FakeMailer(self.engine).sent if m.to == email][-1]
        token = re.search(r"token=([\w-]+)", mail.text).group(1)  # type: ignore[union-attr]
        assert self.post("/login/verify", token=token).status_code == 303


@pytest.fixture
def browser(app_factory: Callable[[], TestClient], engine: Engine) -> Callable[[], Browser]:
    return lambda: Browser(app_factory(), engine)


@pytest.fixture
def fake_clock(engine: Engine) -> FakeClock:
    return FakeClock(engine)
