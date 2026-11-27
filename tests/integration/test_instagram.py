"""The Instagram connection (M2-02): login with protection against forged answers, one account
per workspace, the token stored encrypted, the daily check with its mail."""

import logging
import re
from collections.abc import Callable
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from postloop.adapters.fake.basics import FakeClock, FakeMailer
from postloop.adapters.fake.instagram import TOKEN, FakeInstagram
from postloop.config import Settings
from postloop.domain.errors import TemporaryError
from postloop.jobs import tasks
from postloop.ports.types import Mail, TokenBundle
from postloop.secrets import SecretBox
from postloop.services import instagram
from tests.integration.conftest import Browser
from tests.integration.test_media import member

Factory = Callable[[], Browser]
CALLBACK = "/settings/instagram/callback"


def stored(engine: Engine) -> list[tuple[str, str, str, str]]:
    with engine.connect() as c:
        q = (
            "select w.name, c.external_id, c.display_name, c.status from connection c "
            "join workspace w on w.id = c.workspace_id where c.kind = 'instagram' order by w.name"
        )
        return [(name, ext, shown, status) for name, ext, shown, status in c.execute(text(q))]


def start(b: Browser) -> dict[str, str]:
    """Presses "Instagram verbinden"; returns what the practice login page was called with."""
    r = b.post("/settings/instagram/connect")
    assert r.status_code == 303 and r.headers["location"].startswith("/dev/instagram-login?")
    assert b.c.get(r.headers["location"]).status_code == 200
    return {k: v[0] for k, v in parse_qs(urlsplit(r.headers["location"]).query).items()}


def answer(b: Browser, login: dict[str, str], outcome: str = "allow", account: str = "") -> str:
    """Presses a button on the practice login page; returns the address Meta would send back to."""
    r = b.c.get(
        "/dev/instagram-login/answer", params={**login, "outcome": outcome, "account": account}
    )
    assert r.status_code == 303
    return str(r.headers["location"])


def connect(b: Browser, outcome: str = "allow", account: str = "") -> httpx2.Response:
    back: httpx2.Response = b.c.get(answer(b, start(b), outcome, account))
    return back


def test_connect_click_through(
    browser: Factory, engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    b = member(browser)
    page = b.c.get("/settings").text
    assert "Instagram verbinden" in page and "professionelles Konto" in page
    with caplog.at_level(logging.DEBUG):
        login = start(b)
        assert login["redirect_uri"] == f"http://testserver{CALLBACK}"
        r = b.c.get(answer(b, login))
    assert r.status_code == 303 and r.headers["location"] == "/settings"
    assert stored(engine) == [("Laden", "fake-account", "fake_shop", "ok")]
    page = b.c.get("/settings").text
    assert "Verbunden mit @fake_shop" in page and "Instagram verbinden" not in page
    assert "Neu verbinden" in page and "Trennen" in page and "Handlung nötig" not in page
    picture = re.search(r'<img src="([^"]+)" alt="Profilbild von @fake_shop"', page)
    assert picture and b.c.get(picture.group(1)).headers["content-type"] == "image/jpeg"
    with engine.connect() as c:
        secret = c.execute(text("select secret_encrypted from connection")).scalar_one()
        audit = c.execute(text("select action, details::text from audit_log")).all()
    assert TOKEN not in secret and SecretBox(Settings()).decrypt(secret) == TOKEN  # R5
    assert TOKEN not in page and TOKEN not in caplog.text and TOKEN not in str(audit)
    assert ("connection.saved", '{"kind": "instagram", "account": "fake_shop"}') in [
        tuple(a) for a in audit
    ]


def test_forged_answer_is_refused(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    # nobody started a login in this browser
    r = b.c.get(CALLBACK, params={"code": "fake-code", "state": "made-up"})
    assert r.status_code == 400 and "nicht zuordnen" in r.text
    assert b.c.get(CALLBACK, params={"code": "fake-code"}).status_code == 400  # no state at all
    # a login was started, but the answer carries another state
    login = start(b)
    for state in ("made-up", "", login["state"][:-1]):
        r = b.c.get(CALLBACK, params={"code": "fake-code", "state": state})
        assert r.status_code == 400 and "nicht zuordnen" in r.text, state
    # an attacker's own valid answer, opened in the victim's browser
    attacker = member(browser, "boese@example.com", "Fremder Laden")
    theirs = answer(attacker, start(attacker))
    assert b.c.get(theirs).status_code == 400
    # the right state without a code does nothing either
    assert b.c.get(CALLBACK, params={"state": login["state"]}).status_code == 400
    assert stored(engine) == []
    # the untouched login still works afterwards
    assert b.c.get(answer(b, login)).status_code == 303 and len(stored(engine)) == 1


def test_practice_login_only_leads_back_into_the_app(browser: Factory) -> None:
    b = member(browser)
    elsewhere = {"state": "x", "redirect_uri": "https://example.org/settings/instagram/callback"}
    assert b.c.get("/dev/instagram-login", params=elsewhere).status_code == 404
    assert b.c.get("/dev/instagram-login/answer", params=elsewhere).status_code == 404


@pytest.mark.parametrize(
    ("outcome", "status", "explanation"),
    [
        ("cancel", 200, "Die Anmeldung bei Meta wurde abgebrochen"),
        ("none", 400, "Verbinden lassen sich nur professionelle Konten"),
        ("several", 400, "Du hast mehrere Instagram-Konten freigegeben."),
    ],
)
def test_login_without_a_usable_account_is_explained(
    browser: Factory, engine: Engine, outcome: str, status: int, explanation: str
) -> None:
    b = member(browser)
    r = connect(b, outcome)
    assert r.status_code == status and explanation in r.text
    for part in ("Was wir versucht haben", "Was du tun kannst"):  # the three-part explanation
        assert part in r.text
    assert stored(engine) == [] and "Instagram verbinden" in b.c.get("/settings").text


def test_unknown_code_is_explained(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    login = start(b)
    r = b.c.get(CALLBACK, params={"code": "used-or-wrong", "state": login["state"]})
    assert r.status_code == 400 and "ließ sich nicht abschließen" in r.text
    assert stored(engine) == []


def test_an_account_belongs_to_one_workspace_only(browser: Factory, engine: Engine) -> None:
    a = member(browser, "a@example.com", "Laden A")
    b = member(browser, "b@example.com", "Laden B")
    assert connect(a).status_code == 303
    r = connect(b)
    assert r.status_code == 409 and "schon mit einem anderen Shop verbunden" in r.text
    assert stored(engine) == [("Laden A", "fake-account", "fake_shop", "ok")]
    assert "Instagram verbinden" in b.c.get("/settings").text
    assert connect(b, account="laden_b").status_code == 303
    assert stored(engine)[1] == ("Laden B", "fake-laden_b", "laden_b", "ok")


def test_reconnecting_keeps_the_account_and_refuses_another(
    browser: Factory, engine: Engine
) -> None:
    b = member(browser)
    assert connect(b).status_code == 303
    assert connect(b).status_code == 303  # "Neu verbinden" with the same account
    r = connect(b, account="anderes_konto")
    assert r.status_code == 409 and "bereits mit einem anderen Instagram-Konto" in r.text
    assert stored(engine) == [("Laden", "fake-account", "fake_shop", "ok")]


def test_disconnect_deletes_token_and_picture(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    connect(b)
    picture = re.search(r'<img src="([^"]+)"', b.c.get("/settings").text).group(1)  # type: ignore[union-attr]
    assert b.post("/settings/instagram/disconnect").status_code == 303
    assert stored(engine) == [] and b.c.get(picture).status_code == 404
    assert "Instagram verbinden" in b.c.get("/settings").text
    with engine.connect() as c:
        actions = c.execute(text("select action from audit_log")).scalars().all()
    assert "connection.removed" in actions
    assert connect(b, account="neues_konto").status_code == 303  # free to choose again


def test_only_the_owner_connects_instagram(browser: Factory, engine: Engine) -> None:
    o = member(browser)
    o.post("/team/invite", email="frei@example.com")
    f = browser()
    f.login("frei@example.com")
    assert f.post("/settings/instagram/connect").status_code == 403
    assert f.c.get(CALLBACK, params={"code": "fake-code", "state": "x"}).status_code == 403
    connect(o)
    assert f.post("/settings/instagram/disconnect").status_code == 403
    assert len(stored(engine)) == 1


def test_broken_connection_is_marked_and_the_owner_mailed_once(
    browser: Factory, engine: Engine, fake_clock: FakeClock
) -> None:
    b = member(browser)
    b.post("/team/invite", email="frei@example.com")
    connect(b)
    fake_instagram = FakeInstagram(engine, fake_clock)

    def mails() -> list[Mail]:
        return [m for m in FakeMailer(engine).sent if "Instagram" in m.subject]

    fake_instagram.inject("token_expired")
    tasks.refresh_instagram_tokens(0)  # checked a moment ago, when connecting: not due yet
    assert stored(engine)[0][3] == "ok" and mails() == []

    fake_clock.set(fake_clock.now() + timedelta(hours=21))
    tasks.refresh_instagram_tokens(0)
    assert stored(engine)[0][3] == "expired"
    (mail,) = mails()
    assert mail.to == "inhaber@example.com" and "@fake_shop" in mail.text and "Laden" in mail.text
    assert "Neu verbinden: http://localhost:8000/settings" in mail.text
    assert mail.html and ">Neu verbinden</a>" in mail.html and TOKEN not in mail.text + mail.html
    page = b.c.get("/settings").text
    assert "Handlung nötig" in page and "Neu verbinden" in page

    fake_clock.set(fake_clock.now() + timedelta(hours=21))
    tasks.refresh_instagram_tokens(0)  # still broken: no second mail
    assert len(mails()) == 1 and stored(engine)[0][3] == "expired"

    fake_instagram.inject(None)
    assert connect(b).status_code == 303  # the owner follows the mail
    assert stored(engine)[0][3] == "ok" and "Handlung nötig" not in b.c.get("/settings").text


def test_check_leaves_everything_alone_when_instagram_is_down(
    browser: Factory, engine: Engine, fake_clock: FakeClock
) -> None:
    connect(member(browser))

    class Down(FakeInstagram):
        def refresh_token(self, token: str) -> TokenBundle:
            raise TemporaryError(
                "instagram.unreachable.what",
                "instagram.unreachable.tried",
                "instagram.unreachable.todo",
            )

    later = fake_clock.now() + timedelta(days=2)
    with Session(engine) as db, db.begin():
        (workspace_id,) = instagram.due_for_check(db, later)
        before = instagram.get(db, workspace_id).last_checked_at  # type: ignore[union-attr]
        instagram.check(
            db,
            Down(engine, fake_clock),
            SecretBox(Settings()),
            FakeMailer(engine),
            later,
            workspace_id,
            "http://x",
        )
        after = instagram.get(db, workspace_id)
        assert after is not None and after.status == "ok" and after.last_checked_at == before
    assert [m for m in FakeMailer(engine).sent if "Instagram" in m.subject] == []
