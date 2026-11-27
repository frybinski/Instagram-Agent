import re
import uuid
from collections.abc import Callable
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text

from postloop.adapters.fake.basics import FakeClock, FakeMailer
from postloop.config import Settings
from postloop.main import create_app
from tests.integration.conftest import Browser, _wipe, picture
from tests.integration.isolation import WORKSPACE_ROUTES

Factory = Callable[[], Browser]


def owner(
    browser: Factory, email: str = "inhaber@example.com", shop: str = "Blumenladen"
) -> Browser:
    b = browser()
    b.login(email)
    b.post("/welcome", name=shop)
    return b


def test_full_login_flow(browser: Factory) -> None:
    b = browser()
    assert b.c.get("/").headers["location"] == "/login"
    b.login("neu@example.com")
    assert b.c.get("/").headers["location"] == "/welcome"
    b.post("/welcome", name="Blumenladen")
    r = b.c.get("/")
    assert r.status_code == 200 and "Blumenladen" in r.text and "neu@example.com" in r.text
    assert b.post("/logout").status_code == 303
    assert b.c.get("/").headers["location"] == "/login"


def test_login_page_does_not_reveal_known_addresses(browser: Factory) -> None:
    owner(browser, "bekannt@example.com")
    b = browser()
    a, c = (
        b.post("/login", email="bekannt@example.com"),
        b.post("/login", email="fremd@example.com"),
    )
    assert (a.status_code, a.text) == (c.status_code, c.text)


def test_opening_link_does_not_use_it_up(browser: Factory, engine: Engine) -> None:
    b = browser()
    b.post("/login", email="x@example.com")
    token = FakeMailer(engine).sent[-1].text.split("token=")[1].split()[0]
    assert b.c.get(f"/login/verify?token={token}").status_code == 200
    assert b.post("/login/verify", token=token).status_code == 303


def test_used_and_expired_links(browser: Factory, engine: Engine, fake_clock: FakeClock) -> None:
    b = browser()
    b.post("/login", email="x@example.com")
    token = FakeMailer(engine).sent[-1].text.split("token=")[1].split()[0]
    assert b.post("/login/verify", token=token).status_code == 303
    again = b.post("/login/verify", token=token)
    assert again.status_code == 410 and "Link funktioniert nicht mehr" in again.text
    b.post("/login", email="x@example.com")
    token = FakeMailer(engine).sent[-1].text.split("token=")[1].split()[0]
    fake_clock.advance(timedelta(minutes=16))
    assert b.post("/login/verify", token=token).status_code == 410


def test_csrf_is_required_for_writes(browser: Factory) -> None:
    b = browser()
    assert b.c.post("/login", data={"email": "a@example.com"}).status_code == 403
    assert b.c.post("/login", data={"email": "a@example.com", "csrf_token": "x"}).status_code == 403
    # HTMX style: token in the header
    ok = b.c.post(
        "/login", data={"email": "a@example.com"}, headers={"X-CSRF-Token": b.c.cookies["csrf"]}
    )
    assert ok.status_code == 200


def test_login_attempts_are_limited(browser: Factory, engine: Engine) -> None:
    b = browser()
    for _ in range(8):
        b.post("/login", email="spam@example.com")
    assert len(FakeMailer(engine).sent) == 5


def test_login_attempts_are_limited_per_client(browser: Factory, engine: Engine) -> None:
    b = browser()
    for i in range(23):
        b.post("/login", email=f"adresse-{i}@example.com")
    assert len(FakeMailer(engine).sent) == 20


def test_invite_roles_and_removal(browser: Factory) -> None:
    o = owner(browser)
    o.post("/team/invite", email="frei@example.com")
    f = browser()
    f.login("frei@example.com")  # invited users log in with the mailed link
    assert "Blumenladen" in f.c.get("/").text
    r = f.c.get("/team")  # owner-only page: friendly message, not a crash
    assert r.status_code == 403 and "Das darf nur der Inhaber" in r.text
    assert f.post("/team/invite", email="x@example.com").status_code == 403
    page = o.c.get("/team").text
    mid = re.search(r"/team/([0-9a-f-]{36})/remove", page).group(1)  # type: ignore[union-attr]
    o.post(f"/team/{mid}/remove")
    assert f.c.get("/").headers["location"] == "/welcome"  # no workspace left


def test_switch_workspace_only_to_own(browser: Factory, engine: Engine) -> None:
    a = owner(browser, "a@example.com", "Laden A")
    owner(browser, "b@example.com", "Laden B")
    with engine.connect() as c:
        b_id = c.execute(text("select id from workspace where name='Laden B'")).scalar_one()
    a.post("/switch", workspace_id=str(b_id))
    assert "Laden A" in a.c.get("/").text  # foreign workspace ignored
    assert "<select" not in a.c.get("/").text  # no switcher with a single workspace


def test_workspaces_are_isolated(browser: Factory) -> None:
    a = owner(browser, "a@example.com", "Laden Alpha")
    b = owner(browser, "b@example.com", "Laden Beta")
    b.post("/team/invite", email="beta-helfer@example.com")
    assert "beta-foto" in b.upload(("beta-foto.jpg", picture())).text
    b.post("/settings/ai", secret="sk-ant-api03-key-of-workspace-beta-Bq9Z")
    from tests.integration.test_instagram import connect

    assert connect(b, account="beta_konto").status_code == 303
    for path in WORKSPACE_ROUTES:
        body = a.c.get(path).text
        assert a.c.get(path).status_code == 200
        for foreign in (
            "Laden Beta",
            "beta-helfer",
            "b@example.com",
            "beta-foto",
            "Bq9Z",
            "beta_konto",
        ):
            assert foreign not in body, (path, foreign)


def test_failed_save_shows_error_instead_of_success(
    app_factory: Callable[[], TestClient], engine: Engine
) -> None:
    client = TestClient(app_factory().app, follow_redirects=False, raise_server_exceptions=False)
    b = Browser(client, engine)
    b.login("x@example.com")

    def boom(conn: object) -> None:
        raise RuntimeError("database gone")

    event.listen(engine, "commit", boom)
    try:
        r = b.post("/welcome", name="Laden")
    finally:
        event.remove(engine, "commit", boom)
    assert r.status_code == 500 and "Etwas ist schiefgegangen" in r.text


def test_login_limit_resets_with_time(
    browser: Factory, engine: Engine, fake_clock: FakeClock
) -> None:
    b = browser()
    for _ in range(6):
        b.post("/login", email="oft@example.com")
        fake_clock.advance(timedelta(minutes=16))
    assert len(FakeMailer(engine).sent) == 6


def test_session_cookie_is_secure_and_renewed(engine: Engine) -> None:
    _wipe(engine)
    app = create_app(Settings(fake_mode=True, public_base_url="https://shop.example"), engine)
    b = Browser(TestClient(app, base_url="https://shop.example", follow_redirects=False), engine)
    b.post("/login", email="x@example.com")
    token = FakeMailer(engine).sent[-1].text.split("token=")[1].split()[0]
    for r in (b.post("/login/verify", token=token), b.c.get("/")):  # login, then a later request
        cookie = r.headers["set-cookie"]
        assert "session=" in cookie and "Secure" in cookie and "Max-Age=2592000" in cookie
    gone = b.post("/logout").headers["set-cookie"]
    assert "Max-Age=0" in gone and "Max-Age=2592000" not in gone
    _wipe(engine)


def test_invite_checks_address_and_is_limited(browser: Factory, engine: Engine) -> None:
    o = owner(browser)
    r = o.post("/team/invite", email="kein-at-zeichen")
    assert r.status_code == 422 and "stimmt so nicht" in r.text
    assert o.post("/team/invite", email="a" * 400 + "@example.com").status_code == 422
    for _ in range(7):
        o.post("/team/invite", email="oft@example.com")
        page = o.c.get("/team").text
        mid = re.search(r"/team/([0-9a-f-]{36})/remove", page).group(1)  # type: ignore[union-attr]
        o.post(f"/team/{mid}/remove")
    assert len([m for m in FakeMailer(engine).sent if m.to == "oft@example.com"]) == 5


def test_every_writing_route_requires_csrf(app_factory: Callable[[], TestClient]) -> None:
    client = app_factory()
    client.get("/login")  # has the cookie, but sends no token
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    writing = [
        (method, re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path))  # any id does: CSRF comes first
        for path, operations in paths.items()
        for method in operations
        if method not in ("get", "head", "options")
    ]
    assert len(writing) >= 6
    for method, path in writing:
        assert client.request(method, path).status_code == 403, (method, path)


def test_unknown_pages_and_incomplete_forms_show_the_error_page(browser: Factory) -> None:
    b = browser()
    for r, status, shown in (
        (b.c.get("/gibt-es-nicht"), 404, "Diese Seite gibt es nicht."),
        (b.c.get("/logout"), 405, "Diese Seite gibt es nicht."),  # exists only as POST
        (b.post("/login/verify"), 422, "Da fehlt noch eine Angabe."),
    ):
        assert r.status_code == status and shown in r.text and "Zur Übersicht" in r.text
        assert "text/html" in r.headers["content-type"]


def test_owner_cannot_remove_members_of_another_workspace(browser: Factory, engine: Engine) -> None:
    a = owner(browser, "a@example.com", "Laden A")
    b = owner(browser, "b@example.com", "Laden B")
    b.post("/team/invite", email="helfer@example.com")
    with engine.connect() as c:
        mid = c.execute(text("select id from membership where role='approver'")).scalar_one()
        a.post(f"/team/{mid}/remove")
        assert (
            c.execute(text("select count(*) from membership where role='approver'")).scalar() == 1
        )
