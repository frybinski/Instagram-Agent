"""Task convention (all later jobs follow it):
- a task receives only IDs and plain values, never objects;
- it opens its own session and calls a service in postloop.services;
- it is idempotent: running it twice (retry, double delivery) leaves the same result.
Periodic tasks find due work themselves and catch up on what was missed (ARCHITEKTUR.md section 9).
"""

import logging
import uuid

from procrastinate import RetryStrategy
from sqlalchemy import text
from sqlalchemy.orm import Session

from postloop.adapters.fake.state import State
from postloop.config import get_settings
from postloop.db.session import get_engine
from postloop.domain.errors import TemporaryError, UserFacingError
from postloop.jobs.app import queue
from postloop.secrets import SecretBox
from postloop.services import instagram, media
from postloop.wiring import build_ports

log = logging.getLogger(__name__)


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


def _failed(workspace_id: uuid.UUID, asset_id: uuid.UUID, err: UserFacingError) -> bool:
    """Counts a failure that may pass by itself, in its own transaction. True: gave up."""
    with Session(get_engine()) as db, db.begin():
        return media.note_temporary_failure(db, workspace_id, asset_id, err)


def _tag(workspace_id: uuid.UUID, asset_id: uuid.UUID) -> None:
    ports = build_ports(get_settings(), get_engine())
    try:
        with Session(get_engine()) as db, db.begin():
            media.tag_asset(db, ports.storage, ports.models, workspace_id, asset_id)
    except media.NotThereYet:
        raise
    except TemporaryError as err:  # the provider may be back soon: the catch-up run tries again
        if not _failed(workspace_id, asset_id, err):
            raise
    except UserFacingError as err:  # key, credit, monthly limit, ...: shown at the picture
        with Session(get_engine()) as db, db.begin():
            media.set_tag_error(db, workspace_id, asset_id, err)
    except Exception:  # a bug or a missing file: counted too, or the picture would wait forever
        unexpected = TemporaryError(
            "error.what.unexpected", "error.tried.unexpected", "error.todo.unexpected"
        )
        if not _failed(workspace_id, asset_id, unexpected):
            raise
        log.exception("tagging gave up on picture %s", asset_id)


# Deferred by the upload while its transaction may still be open: a picture that is not there
# yet makes the job fail, and it tries again a few seconds later. Nothing else is repeated here:
# a provider that is down is left to the catch-up run, so no request goes out in quick bursts.
@queue.task(
    name="tag_asset",
    retry=RetryStrategy(max_attempts=4, wait=3, retry_exceptions=[media.NotThereYet]),
)
def tag_asset(workspace_id: str, asset_id: str) -> None:
    _tag(uuid.UUID(workspace_id), uuid.UUID(asset_id))


@queue.periodic(cron="*/5 * * * *", periodic_id="tag_pending_assets")
@queue.task(name="tag_pending_assets")
def tag_pending_assets(timestamp: int) -> None:
    """Catches up on pictures whose own job got lost or gave up."""
    with Session(get_engine()) as db:
        pending = media.untagged_assets(db)
    for workspace_id, asset_id in pending:
        try:
            _tag(workspace_id, asset_id)
        except Exception:  # one picture must not stop the rest; the next run tries it again
            log.exception("tagging failed for picture %s", asset_id)


# Hourly on purpose: each connection is due once a day, and a run that was missed (worker down)
# is caught up by the next one instead of being skipped until tomorrow.
@queue.periodic(cron="17 * * * *", periodic_id="refresh_instagram_tokens")
@queue.task(name="refresh_instagram_tokens")
def refresh_instagram_tokens(timestamp: int) -> None:
    """Checks the Instagram connections that are due; a broken one is marked and mailed."""
    settings = get_settings()
    ports = build_ports(settings, get_engine())
    now = ports.clock.now()
    with Session(get_engine()) as db:
        due = instagram.due_for_check(db, now)
    for workspace_id in due:
        try:
            with Session(get_engine()) as db, db.begin():
                instagram.check(
                    db,
                    ports.instagram,
                    SecretBox(settings),
                    ports.mailer,
                    now,
                    workspace_id,
                    settings.public_base_url,
                )
        except Exception:  # one workspace must not stop the others; the next run tries again
            log.exception("checking the Instagram connection failed for workspace %s", workspace_id)
