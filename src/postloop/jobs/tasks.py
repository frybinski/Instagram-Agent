"""Task convention (all later jobs follow it):
- a task receives only IDs and plain values, never objects;
- it opens its own session and calls a service in postloop.services;
- it is idempotent: running it twice (retry, double delivery) leaves the same result.
Periodic tasks find due work themselves and catch up on what was missed (ARCHITEKTUR.md section 9).
"""

from procrastinate import RetryStrategy
from sqlalchemy import text

from postloop.adapters.fake.state import State
from postloop.db.session import get_engine
from postloop.jobs.app import queue


def beat(name: str = "heartbeat") -> None:
    with get_engine().begin() as c:
        c.execute(
            text(
                "INSERT INTO worker_heartbeat (name, last_run_at) VALUES (:n, now()) "
                "ON CONFLICT (name) DO UPDATE SET last_run_at = now()"
            ),
            {"n": name},
        )


@queue.periodic(cron="* * * * *", periodic_id="heartbeat")
@queue.task(name="heartbeat")
def heartbeat(timestamp: int) -> None:
    beat()


@queue.task(name="echo_example", retry=RetryStrategy(max_attempts=3, wait=0))
def echo_example(key: str, fail_first: int = 0) -> None:
    """Example of the convention: counts its runs and fails the first `fail_first` times."""
    state = State(get_engine())
    runs = (state.get(f"job:{key}") or 0) + 1
    state.put(f"job:{key}", runs)
    if runs <= fail_first:
        raise RuntimeError(f"planned failure {runs}")
