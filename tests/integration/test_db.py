import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.db.base import Base
from postloop.main import create_app
from tests.integration.conftest import alembic_config, make_user, make_workspace

# R4: tables without workspace_id (shared or login-related), see ARCHITEKTUR.md section 4.
NO_WORKSPACE = {"workspace", "user", "login_token", "session", "model_preset", "model_price",
                "fake_state", "alembic_version", "worker_heartbeat"}  # fmt: skip


def test_every_table_has_workspace_id(engine: Engine) -> None:
    insp = inspect(engine)
    for table in insp.get_table_names():
        if table in NO_WORKSPACE or table.startswith("procrastinate_"):
            continue
        assert "workspace_id" in {c["name"] for c in insp.get_columns(table)}, table


def test_migrations_match_models(engine: Engine) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with engine.connect() as c:
        diff = compare_metadata(
            MigrationContext.configure(
                c,
                opts={
                    "compare_type": True,
                    "include_object": lambda o, n, t, r, c: not n.startswith("procrastinate_"),
                },
            ),
            Base.metadata,
        )
    assert diff == []


def test_downgrade_and_upgrade(engine: Engine) -> None:
    with engine.begin() as c:
        command.downgrade(alembic_config(c), "base")
        assert inspect(c).get_table_names() == ["alembic_version"]
        command.upgrade(alembic_config(c), "head")


def test_audit_log_and_workspace_defaults(db: Session) -> None:
    ws = make_workspace(db)
    u = make_user(db, "a@example.com", ws)
    assert (ws.timezone, ws.posts_per_week, ws.dry_run) == ("Europe/Berlin", 3, True)
    row = write_audit(db, ws.id, "post.approved", "post", actor_user_id=u.id, details={"x": 1})
    assert row.created_at is not None and row.details == {"x": 1}
    assert write_audit(db, ws.id, "post.scheduled", "post").actor_user_id is None


def test_healthz_ok_and_fails_without_database(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = TestClient(create_app())
    monkeypatch.setattr("postloop.main.get_engine", lambda: engine)
    with engine.begin() as conn:  # a live worker
        conn.execute(text("DELETE FROM worker_heartbeat"))
        conn.execute(text("INSERT INTO worker_heartbeat VALUES ('heartbeat', now())"))
    assert c.get("/healthz").json() == {"status": "ok"}
    dead = create_engine(
        "postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 1}
    )
    monkeypatch.setattr("postloop.main.get_engine", lambda: dead)
    r = c.get("/healthz")
    assert r.status_code == 503 and r.json()["status"] == "error"
