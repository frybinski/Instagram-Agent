import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine

from postloop.adapters.fake.basics import FakeClock, FakeMailer
from postloop.adapters.fake.instagram import (
    HISTORY_SIZE,
    MOTIF_EFFECT,
    TOKEN,
    FakeInstagram,
    TokenExpiredError,
    history_post,
)
from postloop.adapters.fake.state import State
from postloop.adapters.system_clock import SystemClock
from postloop.learning.schema import SCHEMA
from postloop.ports import Clock, InstagramClient, Mailer, MediaSource, ModelGateway, Storage
from postloop.ports.types import (
    ContainerRequest,
    JudgeRequest,
    SourceFile,
    SourceRef,
    TagRequest,
    WriteRequest,
)
from tests.integration.conftest import TEST_DB

WS = uuid.uuid4()


def test_clock(clock: Clock) -> None:
    now = clock.now()
    assert now.tzinfo is not None and now.utcoffset() == timedelta(0)
    assert clock.now() == now  # does not tick by itself


def test_fake_clock_is_adjustable(engine) -> None:  # type: ignore[no-untyped-def]
    c = FakeClock(engine)
    c.set(datetime(2026, 3, 1, tzinfo=UTC))
    c.advance(timedelta(hours=2))
    assert c.now() == datetime(2026, 3, 1, 2, tzinfo=UTC)


def test_fake_clock_follows_real_time_until_set(engine) -> None:  # type: ignore[no-untyped-def]
    assert abs(FakeClock(engine).now() - SystemClock().now()) < timedelta(seconds=5)


def test_storage(storage: Storage) -> None:
    storage.put("a/b.jpg", b"xyz", "image/jpeg")
    assert storage.get("a/b.jpg") == b"xyz"
    assert "a/b.jpg" in storage.signed_url("a/b.jpg", timedelta(minutes=5))
    storage.delete("a/b.jpg")
    storage.delete("a/b.jpg")  # deleting twice is fine
    with pytest.raises(KeyError):
        storage.get("a/b.jpg")


def test_storage_rejects_path_escape(storage: Storage) -> None:
    for key in (
        "../evil",
        "ws/a/../b/x.jpg",
        "/etc/passwd",
    ):  # the middle one stays inside the root
        with pytest.raises(ValueError):
            storage.put(key, b"x", "text/plain")
        with pytest.raises(ValueError):
            storage.get(key)


def test_mailer(mailer: Mailer) -> None:
    mailer.send("a@example.com", "Hallo", "Text")
    mailer.send("b@example.com", "Zwei", "Text2", html="<p>x</p>")
    assert isinstance(mailer, FakeMailer)
    assert [m.to for m in mailer.sent] == ["a@example.com", "b@example.com"]


def test_media_source(media_source: MediaSource) -> None:
    ref = SourceRef("upload", "1")
    with pytest.raises(KeyError):
        media_source.fetch(ref)
    media_source.add(ref, SourceFile(b"\x00\x01", "a.jpg", "upload"))  # type: ignore[attr-defined]
    assert media_source.fetch(ref) == SourceFile(b"\x00\x01", "a.jpg", "upload")


def test_instagram_history(instagram: InstagramClient) -> None:
    items, after = [], None
    while True:
        page = instagram.list_media(TOKEN, after)
        items += page.items
        after = page.next_cursor
        if after is None:
            break
    assert len(items) == HISTORY_SIZE
    assert {m.media_type for m in items} == {"IMAGE", "CAROUSEL", "REELS"}
    assert [m.timestamp for m in items] == sorted((m.timestamp for m in items), reverse=True)


def test_instagram_insights_have_known_effects_and_missing_values(
    instagram: InstagramClient,
) -> None:
    reach: dict[str, list[int]] = {}
    for i in range(HISTORY_SIZE):
        kind, motif = history_post(i)
        ins = instagram.get_insights(TOKEN, f"hist_{i}")
        assert ins.reach is not None
        reach.setdefault(motif, []).append(ins.reach)
        if kind == "CAROUSEL":
            assert ins.shares is None  # missing is None, never 0
    mean = {m: sum(v) / len(v) for m, v in reach.items()}
    assert mean["person"] > mean["produkt"] > mean["detail"]
    assert set(reach) == set(MOTIF_EFFECT)


def test_instagram_publish_flow(instagram: InstagramClient) -> None:
    cid = instagram.create_container(TOKEN, ContainerRequest(["http://x/1.jpg"], "Hallo"))
    assert instagram.get_container_status(TOKEN, cid).state == "FINISHED"
    since = FakeClock(instagram.state.engine).now()  # type: ignore[attr-defined]
    mid = instagram.publish_container(TOKEN, cid)
    found = instagram.find_recent_media(TOKEN, since)
    assert [(m.id, m.caption) for m in found if m.id == mid] == [(mid, "Hallo")]


@pytest.mark.parametrize("fault", ["timeout_before_publish", "timeout_after_publish"])
def test_instagram_timeouts(instagram: InstagramClient, fault: str) -> None:
    assert isinstance(instagram, FakeInstagram)
    cid = instagram.create_container(TOKEN, ContainerRequest(["u"], "Text"))
    since = instagram.clock.now()
    instagram.inject(fault)  # type: ignore[arg-type]
    with pytest.raises(TimeoutError):
        instagram.publish_container(TOKEN, cid)
    published = [m for m in instagram.find_recent_media(TOKEN, since) if m.caption == "Text"]
    assert len(published) == (1 if fault == "timeout_after_publish" else 0)


def test_instagram_login_and_account(instagram: InstagramClient) -> None:
    assert isinstance(instagram, FakeInstagram)
    assert "state-1" in instagram.login_url("state-1", "http://app/back")
    bundle = instagram.exchange_code("fake-code", "http://app/back")
    account = instagram.get_account(bundle.access_token)
    assert account.id and account.username and account.picture
    assert instagram.refresh_token(bundle.access_token).access_token == bundle.access_token
    instagram.inject("token_expired")
    with pytest.raises(TokenExpiredError):
        instagram.refresh_token(bundle.access_token)


def test_instagram_container_error_and_expired_token(instagram: InstagramClient) -> None:
    assert isinstance(instagram, FakeInstagram)
    cid = instagram.create_container(TOKEN, ContainerRequest(["u"], "x"))
    instagram.inject("container_error")
    assert instagram.get_container_status(TOKEN, cid).state == "ERROR"
    instagram.inject("token_expired")
    with pytest.raises(TokenExpiredError):
        instagram.get_account(TOKEN)


def test_gateway(gateway: ModelGateway) -> None:
    tag = gateway.tag_image(WS, TagRequest("abc", lambda: b""))
    assert tag == gateway.tag_image(WS, TagRequest("abc", lambda: b"")) and 0 <= tag.confidence <= 1
    assert tag.motif in SCHEMA["motif"] and tag.description
    draft = gateway.write_caption(WS, WriteRequest("Kerze"))
    assert "Kerze" in draft.text
    v = gateway.judge_caption(WS, JudgeRequest(draft.text))
    assert v == gateway.judge_caption(WS, JudgeRequest(draft.text))
    assert all(1 <= s <= 5 for s in v.scores.values())
    assert gateway.list_models(WS, "openrouter")
    assert gateway.check_key("openrouter", "k").ok and not gateway.check_key("openrouter", "").ok
    assert gateway.calls("tag_image") == 2  # type: ignore[attr-defined]


def test_two_processes_share_state(engine) -> None:  # type: ignore[no-untyped-def]
    other = create_engine(TEST_DB)  # a second connection pool stands in for a second process
    try:
        FakeMailer(engine).send("a@example.com", "s", "t")
        assert [m.to for m in FakeMailer(other).sent] == ["a@example.com"]
        State(other).put("k", {"v": 1})
        assert State(engine).get("k") == {"v": 1}
    finally:
        other.dispose()
