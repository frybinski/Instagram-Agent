import hashlib
import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from postloop.adapters.fake.models import FakeModelGateway
from postloop.domain.errors import TemporaryError, UserFacingError
from postloop.jobs import tasks
from postloop.jobs.app import queue
from postloop.learning.schema import SCHEMA
from postloop.models import MediaAsset
from postloop.ports.types import TagRequest, TagResult
from postloop.services import media
from postloop.web.texts.de import TEXTS
from postloop.wiring import build_ports
from tests.integration.conftest import Browser, make_workspace, picture
from tests.integration.test_media import ids, member

Factory = Callable[[], Browser]
Run = Callable[[], None]
PENDING = "Wird gerade erkannt"


def rows(engine: Engine) -> list[tuple[str, str]]:
    with engine.connect() as c:
        found = c.execute(text("select origin, value from asset_tag order by origin"))
        return [(origin, value) for origin, value in found]


def picture_with_confidence(engine: Engine, low: bool) -> bytes:
    """A picture the fake tagger is unsure (or sure) about."""
    for shade in range(256):
        data = picture((shade, 10, 10))
        req = TagRequest(hashlib.sha256(data).hexdigest(), lambda: b"")
        if (FakeModelGateway(engine).tag_image(uuid.uuid4(), req).confidence < 0.6) == low:
            return data
    raise AssertionError("no such picture")


def test_uploaded_picture_is_tagged_by_its_job(browser: Factory, run_jobs: Run) -> None:
    b = member(browser)
    page = b.upload(("kerze.jpg", picture())).text
    assert PENDING in page and "every 2s" in page  # the grid keeps asking until the tag is there
    assert [j["task_name"] for j in queue.connector.jobs.values()] == ["tag_asset"]  # type: ignore[attr-defined]
    run_jobs()
    page = b.c.get("/media").text
    assert PENDING not in page and "every 2s" not in page
    assert any(TEXTS[f"schema.motif.{m}"] in page for m in SCHEMA["motif"])
    assert "Ein Foto aus dem Shop." in b.c.get(f"/media/{ids(page)[0]}").text  # description


def test_correction_stays_after_detecting_again(
    browser: Factory, engine: Engine, run_jobs: Run
) -> None:
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    ((_, model),) = rows(engine)
    mine = next(m for m in SCHEMA["motif"] if m != model)
    assert b.post(f"/media/{asset}/motif", motif=mine).status_code == 303
    shown = f'value="{mine}" selected'
    assert shown in b.c.get(f"/media/{asset}").text
    assert b.post(f"/media/{asset}/retag").status_code == 303
    assert rows(engine) == [("human", mine)]  # the model's row is gone until the job has run
    assert PENDING not in b.c.get(f"/media/{asset}").text  # the user's tag is shown meanwhile
    run_jobs()
    assert rows(engine) == [("human", mine), ("model", model)]  # only the model's row was written
    detail = b.c.get(f"/media/{asset}").text
    assert shown in detail and "von dir festgelegt" in detail  # R9: the correction counts
    with Session(engine) as db:
        a = db.get_one(MediaAsset, uuid.UUID(asset))
        tag = media.effective_tags(db, a.workspace_id, [a.id])[a.id]["motif"]
        assert (tag.value, tag.origin, tag.please_check) == (mine, "human", False)


def test_unsure_tags_ask_to_be_checked(browser: Factory, engine: Engine, run_jobs: Run) -> None:
    b = member(browser)
    b.upload(("unsicher.jpg", picture_with_confidence(engine, low=True)))
    run_jobs()
    assert "Bitte prüfen" in b.c.get("/media").text
    b2 = member(browser, "zwei@example.com")
    b2.upload(("sicher.jpg", picture_with_confidence(engine, low=False)))
    run_jobs()
    assert "Bitte prüfen" not in b2.c.get("/media").text


def test_catch_up_job_tags_what_was_left_behind(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    b.upload(("eins.jpg", picture("red")), ("zwei.jpg", picture("blue")))
    queue.connector.reset()  # type: ignore[attr-defined]  # as if both jobs were lost
    tasks.tag_pending_assets(0)
    assert [origin for origin, _ in rows(engine)] == ["model", "model"]
    tasks.tag_pending_assets(0)  # running again changes nothing
    assert len(rows(engine)) == 2


def test_job_for_a_picture_that_is_not_there_fails_so_it_is_retried() -> None:
    with pytest.raises(media.NotThereYet):
        tasks.tag_asset(str(uuid.uuid4()), str(uuid.uuid4()))


def test_tagger_answers_outside_the_schema_are_refused(db: Session) -> None:
    ws = make_workspace(db)
    asset = MediaAsset(
        workspace_id=ws.id, sha256="c" * 64, original_filename="x.jpg", source="upload",
        jpeg_key="k", status="ready",
    )  # fmt: skip
    db.add(asset)
    db.flush()

    class Tagger(FakeModelGateway):
        answer = TagResult("quatsch", 0.9, "x")

        def tag_image(self, ws: uuid.UUID, req: TagRequest) -> TagResult:
            return self.answer

    tagger = Tagger(db.get_bind())  # type: ignore[arg-type]
    for answer in (TagResult("quatsch", 0.9, "x"), TagResult("person", 1.7, "x")):
        tagger.answer = answer
        with pytest.raises(ValueError):
            media.tag_asset(db, None, tagger, ws.id, asset.id)  # type: ignore[arg-type]


def test_only_schema_values_and_only_own_pictures(
    browser: Factory, engine: Engine, run_jobs: Run
) -> None:
    a = member(browser, "a@example.com", "Laden A")
    asset = ids(a.upload(("a.jpg", picture())).text)[0]
    run_jobs()
    before = rows(engine)
    assert a.post(f"/media/{asset}/motif", motif="quatsch").status_code == 404
    b = member(browser, "b@example.com", "Laden B")
    assert b.post(f"/media/{asset}/motif", motif="person").status_code == 404
    assert b.post(f"/media/{asset}/retag").status_code == 404
    assert rows(engine) == before


class Refusing(FakeModelGateway):
    """A gateway that gives up before any call, as the real one does at the monthly limit."""

    error: UserFacingError = UserFacingError("budget.what", "budget.tried", "budget.todo")

    def tag_image(self, ws: uuid.UUID, req: TagRequest) -> TagResult:
        raise self.error


@pytest.fixture
def refusing(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> type[Refusing]:
    real = build_ports

    def ports(settings: object, eng: Engine) -> object:
        built = real(settings, eng)  # type: ignore[arg-type]
        built.models = Refusing(eng)
        return built

    monkeypatch.setattr("postloop.jobs.tasks.build_ports", ports)
    return Refusing


def test_monthly_limit_shows_a_three_part_message_at_the_picture(
    browser: Factory, engine: Engine, run_jobs: Run, refusing: type[Refusing]
) -> None:
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    assert rows(engine) == []  # nothing was tagged
    detail = b.c.get(f"/media/{asset}").text
    for part in (
        "Die Monatsgrenze für die künstliche Intelligenz ist erreicht.",
        "Wir haben deshalb nichts mehr dorthin geschickt.",
        "Im nächsten Monat geht es von selbst weiter.",
    ):
        assert part in detail
    grid = b.c.get("/media").text
    assert "Nicht erkannt" in grid and PENDING not in grid and "every 2s" not in grid
    with Session(engine) as db:
        (waiting,) = media.untagged_assets(db)  # asking again is free, so the catch-up run does
        assert str(waiting[1]) == asset
    b.post(f"/media/{asset}/motif", motif="person")  # choosing by hand still works
    assert "Die Monatsgrenze" not in b.c.get(f"/media/{asset}").text


def test_detect_again_clears_the_message_and_tries_once_more(
    browser: Factory, engine: Engine, run_jobs: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    b = member(browser)
    real = build_ports
    monkeypatch.setattr(
        "postloop.jobs.tasks.build_ports", lambda s, e: _with(real(s, e), Refusing(e))
    )
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    monkeypatch.setattr("postloop.jobs.tasks.build_ports", real)  # the limit is lifted
    b.post(f"/media/{asset}/retag")
    run_jobs()
    assert [origin for origin, _ in rows(engine)] == ["model"]
    assert "Die Monatsgrenze" not in b.c.get(f"/media/{asset}").text


def _with(ports: object, models: object) -> object:
    ports.models = models  # type: ignore[attr-defined]
    return ports


def test_provider_that_is_down_is_tried_again_not_shown_as_final(
    browser: Factory, engine: Engine, refusing: type[Refusing], monkeypatch: pytest.MonkeyPatch
) -> None:
    down = TemporaryError(
        "provider.unreachable.what", "provider.unreachable.tried", "provider.unreachable.todo"
    )
    monkeypatch.setattr(refusing, "error", down)
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    with Session(engine) as db:
        a = db.get_one(MediaAsset, uuid.UUID(asset))
        with pytest.raises(TemporaryError):  # the job fails; the catch-up run tries again
            tasks.tag_asset(str(a.workspace_id), asset)
        db.refresh(a)
        assert a.tag_error is None and media.untagged_assets(db) == [(a.workspace_id, a.id)]


def test_after_the_limit_is_lifted_tagging_continues_by_itself(
    browser: Factory, engine: Engine, run_jobs: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    b = member(browser)
    monkeypatch.setattr(
        "postloop.jobs.tasks.build_ports", lambda s, e: _with(build_ports(s, e), Refusing(e))
    )
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    assert "Die Monatsgrenze" in b.c.get(f"/media/{asset}").text
    monkeypatch.setattr("postloop.jobs.tasks.build_ports", build_ports)  # a new month
    tasks.tag_pending_assets(0)  # nobody pressed anything
    assert [origin for origin, _ in rows(engine)] == ["model"]
    assert "Die Monatsgrenze" not in b.c.get(f"/media/{asset}").text


def test_provider_that_stays_down_is_given_up_after_a_while(
    browser: Factory, engine: Engine, refusing: type[Refusing], monkeypatch: pytest.MonkeyPatch
) -> None:
    down = TemporaryError(
        "provider.unreachable.what", "provider.unreachable.tried", "provider.unreachable.todo"
    )
    calls = []

    def tag_image(self: Refusing, ws: uuid.UUID, req: TagRequest) -> TagResult:
        calls.append(ws)
        raise down

    monkeypatch.setattr(refusing, "tag_image", tag_image)
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    queue.connector.reset()  # type: ignore[attr-defined]
    for _ in range(media.MAX_TEMPORARY_FAILURES + 3):
        tasks.tag_pending_assets(0)
    assert len(calls) == media.MAX_TEMPORARY_FAILURES  # then no more requests
    detail = b.c.get(f"/media/{asset}").text
    assert "gerade nicht erreichbar" in detail and PENDING not in detail
    b.post(f"/media/{asset}/retag")  # the user may start it again
    with Session(engine) as db:
        assert db.get_one(MediaAsset, uuid.UUID(asset)).tag_attempts == 0


def test_any_other_failure_is_counted_too_and_ends_with_a_message(
    browser: Factory, engine: Engine, refusing: type[Refusing], monkeypatch: pytest.MonkeyPatch
) -> None:
    def tag_image(self: Refusing, ws: uuid.UUID, req: TagRequest) -> TagResult:
        raise KeyError("stored file is gone")  # as when the gateway cannot load the picture

    monkeypatch.setattr(refusing, "tag_image", tag_image)
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    queue.connector.reset()  # type: ignore[attr-defined]
    for _ in range(media.MAX_TEMPORARY_FAILURES + 2):
        tasks.tag_pending_assets(0)
    detail = b.c.get(f"/media/{asset}").text
    assert "Etwas ist schiefgegangen." in detail and PENDING not in detail  # not waiting forever
    with Session(engine) as db:
        assert media.untagged_assets(db) == []


def test_pressing_detect_again_several_times_is_one_job(browser: Factory, run_jobs: Run) -> None:
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    queue.connector.reset()  # type: ignore[attr-defined]
    for _ in range(3):
        assert b.post(f"/media/{asset}/retag").status_code == 303
    waiting = [j for j in queue.connector.jobs.values() if j["task_name"] == "tag_asset"]  # type: ignore[attr-defined]
    assert len(waiting) == 1


def test_waiting_pictures_of_one_workspace_do_not_crowd_out_another(db: Session) -> None:
    crowd, other = make_workspace(db, "Viele"), make_workspace(db, "Eins")

    def waiting(ws_id: uuid.UUID, n: int) -> None:
        db.add(
            MediaAsset(
                workspace_id=ws_id,
                sha256=f"{n:064d}",
                original_filename="x.jpg",
                source="upload",
                status="ready",
                tag_error={"what": "ai.missing.what", "tried": "", "todo": ""},
            )  # fmt: skip
        )

    for n in range(60):
        waiting(crowd.id, n)
    waiting(other.id, 999)
    db.flush()
    picked = {ws for _ in range(40) for ws, _asset in media.untagged_assets(db)}
    assert other.id in picked  # sooner or later its turn comes; a fixed order never gave it one


FINAL = UserFacingError("provider.key.what", "provider.key.tried", "provider.key.todo")


def given_up(
    browser: Factory, monkeypatch: pytest.MonkeyPatch, run_jobs: Run
) -> tuple[Browser, str]:
    """A picture whose tagging ended with a message that only the user can resolve."""
    refusing = Refusing
    monkeypatch.setattr(refusing, "error", FINAL)
    monkeypatch.setattr(
        "postloop.jobs.tasks.build_ports", lambda s, e: _with(build_ports(s, e), refusing(e))
    )
    b = member(browser)
    asset = ids(b.upload(("kerze.jpg", picture())).text)[0]
    run_jobs()
    assert "Dieser Zugangsschlüssel funktioniert nicht." in b.c.get(f"/media/{asset}").text
    monkeypatch.setattr("postloop.jobs.tasks.build_ports", build_ports)  # the cause is gone
    return b, asset


def test_saving_a_key_lets_the_catch_up_run_tag_what_had_given_up(
    browser: Factory, engine: Engine, run_jobs: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    b, asset = given_up(browser, monkeypatch, run_jobs)
    assert b.post("/settings/ai", secret="sk-ant-api03-a-new-working-key-0000").status_code == 303
    with engine.connect() as c:  # really empty, not a stored "nothing"
        assert (
            c.execute(text("select count(*) from media_asset where tag_error is null")).scalar()
            == 1
        )
    tasks.tag_pending_assets(0)  # nobody presses anything
    assert [origin for origin, _ in rows(engine)] == ["model"]
    assert PENDING not in b.c.get(f"/media/{asset}").text


def test_detect_again_whose_job_gets_lost_is_caught_up(
    browser: Factory, engine: Engine, run_jobs: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    b, asset = given_up(browser, monkeypatch, run_jobs)
    b.post(f"/media/{asset}/retag")
    queue.connector.reset()  # type: ignore[attr-defined]  # the job never runs
    tasks.tag_pending_assets(0)
    assert [origin for origin, _ in rows(engine)] == ["model"]


def test_queue_repeats_only_the_case_of_a_picture_not_saved_yet() -> None:
    assert tasks.tag_asset.retry_strategy.retry_exceptions == [media.NotThereYet]  # type: ignore[union-attr]
