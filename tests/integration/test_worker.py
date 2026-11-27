import asyncio
import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from procrastinate import PsycopgConnector
from sqlalchemy import Engine, text

from postloop.adapters.fake.state import State
from postloop.jobs import tasks
from postloop.jobs.app import queue
from postloop.main import create_app
from tests.integration.conftest import TEST_DB


@pytest.fixture(autouse=True)
def use_test_engine(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    State(engine).clear()
    monkeypatch.setattr(tasks, "get_engine", lambda: engine)


def test_worker_runs_job_and_retries_failures(engine: Engine) -> None:
    key = uuid.uuid4().hex
    conn = PsycopgConnector(conninfo=TEST_DB.replace("+psycopg", ""))
    with queue.replace_connector(conn) as q:
        with q.open():  # defer from synchronous code, like a web route does
            tasks.echo_example.defer(key=key, fail_first=1)

        async def work() -> None:
            async with q.open_async():
                await q.run_worker_async(wait=False, install_signal_handlers=False)

        asyncio.run(work())
    assert State(engine).get(f"job:{key}") == 2  # failed once, retried, succeeded
    with engine.connect() as c:
        status = c.scalar(text("SELECT status FROM procrastinate_jobs ORDER BY id DESC LIMIT 1"))
        c.execute(text("TRUNCATE procrastinate_jobs CASCADE"))
        c.commit()
    assert status == "succeeded"


def test_heartbeat_task_runs_with_in_memory_queue(
    engine: Engine, run_jobs: Callable[[], None]
) -> None:
    with engine.begin() as c:
        c.execute(text("DELETE FROM worker_heartbeat"))
    run_jobs()
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM worker_heartbeat")) == 1


def test_healthz_turns_red_when_worker_stands_still(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("postloop.main.get_engine", lambda: engine)
    client = TestClient(create_app(engine=engine))

    def status(sql: str) -> tuple[int, dict[str, str]]:
        with engine.begin() as c:
            c.execute(text(sql))
        r = client.get("/healthz")
        return r.status_code, r.json()

    assert status("DELETE FROM worker_heartbeat")[0] == 503  # never ran
    tasks_beat = "INSERT INTO worker_heartbeat VALUES ('heartbeat', now() - interval '10 minutes')"
    assert status(tasks_beat) == (503, {"status": "error", "details": "worker"})  # stale
    assert status("UPDATE worker_heartbeat SET last_run_at = now()") == (200, {"status": "ok"})
