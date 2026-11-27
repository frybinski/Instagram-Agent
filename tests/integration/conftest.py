import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session

from postloop.models import Membership, User, Workspace

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postloop:postloop@localhost/postloop_test"
)


def alembic_config(conn: Connection | None = None) -> Config:
    cfg = Config("alembic.ini")
    if conn is not None:
        cfg.attributes["connection"] = conn
    return cfg


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Test database, migrated once per run."""
    os.environ["DATABASE_URL"] = TEST_DB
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
import re  # noqa: E402
from collections.abc import Callable  # noqa: E402

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from postloop.adapters.fake.basics import FakeClock, FakeMailer  # noqa: E402
from postloop.adapters.fake.state import State  # noqa: E402
from postloop.config import Settings  # noqa: E402
from postloop.main import create_app  # noqa: E402


def _wipe(engine: Engine) -> None:
    State(engine).clear()
    with engine.begin() as c:
        c.execute(
            text('TRUNCATE session, login_token, audit_log, membership, workspace, "user" CASCADE')
        )


@pytest.fixture
def app_factory(engine: Engine) -> Iterator[Callable[[], TestClient]]:
    """Returns a function making independent browsers (clients with their own cookies)."""
    _wipe(engine)
    app = create_app(Settings(fake_mode=True, public_base_url="http://testserver"), engine)

    def make() -> TestClient:
        return TestClient(app, follow_redirects=False)

    yield make
    _wipe(engine)


class Browser:
    def __init__(self, client: TestClient, engine: Engine) -> None:
        self.c, self.engine = client, engine
        client.get("/login")  # gets the CSRF cookie

    def post(self, path: str, **data: str) -> httpx.Response:
        r: httpx.Response = self.c.post(path, data={"csrf_token": self.c.cookies["csrf"], **data})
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
