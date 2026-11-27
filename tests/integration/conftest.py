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
