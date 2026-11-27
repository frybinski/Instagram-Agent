import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from postloop.config import Settings
from postloop.main import create_app
from postloop.secrets import SecretBox
from tests.integration.conftest import Browser, _wipe
from tests.integration.test_media import member

Factory = Callable[[], Browser]
KEY = "sk-ant-api03-EIN-GEHEIMER-SCHLUESSEL-x7Kq"


def stored(engine: Engine) -> list[tuple[str, str, str]]:
    with engine.connect() as c:
        q = "select kind, secret_encrypted, secret_hint from connection"
        return [(kind, secret, hint) for kind, secret, hint in c.execute(text(q))]


def test_key_is_stored_encrypted_and_never_shown_or_logged(
    browser: Factory, engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    b = member(browser)
    with caplog.at_level(logging.DEBUG):
        assert b.post("/settings/ai", secret=f"  {KEY} ").status_code == 303
        page = b.c.get("/settings").text
        logging.getLogger("postloop.test").info("someone logs the key by mistake: %s", KEY)
    ((kind, secret, hint),) = stored(engine)
    assert kind == "anthropic" and KEY not in secret and hint == "x7Kq"
    assert SecretBox(Settings()).decrypt(secret) == KEY
    assert "Er endet auf …x7Kq" in page and KEY not in page and "Zuletzt geprüft" in page
    assert KEY not in caplog.text and "by mistake: ***" in caplog.text  # R5
    with engine.connect() as c:
        audit = c.execute(text("select action, details::text from audit_log")).all()
    assert ("connection.saved", '{"kind": "anthropic"}') in [tuple(a) for a in audit]
    assert KEY not in str(audit)


def test_key_that_does_not_work_is_not_stored(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    r = b.post("/settings/ai", secret="   ")  # the stand-in gateway refuses an empty key
    assert r.status_code == 422 and "Dieser Zugangsschlüssel funktioniert nicht." in r.text
    assert stored(engine) == []


def test_check_and_remove(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    b.post("/settings/ai", secret=KEY)
    assert b.post("/settings/ai/check").status_code == 303
    assert "funktioniert nicht mehr" not in b.c.get("/settings").text
    assert b.post("/settings/ai/remove").status_code == 303
    assert stored(engine) == [] and "Er endet auf" not in b.c.get("/settings").text


def test_settings_belong_to_the_owner(browser: Factory, engine: Engine) -> None:
    o = member(browser)
    o.post("/team/invite", email="frei@example.com")
    f = browser()
    f.login("frei@example.com")
    assert f.c.get("/settings").status_code == 403
    assert f.post("/settings/ai", secret=KEY).status_code == 403 and stored(engine) == []
    assert "/settings" not in f.c.get("/").text  # no link in the approver's navigation


def test_server_without_master_key_says_so(engine: Engine) -> None:
    _wipe(engine)
    app = create_app(Settings(fake_mode=True, app_env="production", master_key=""), engine)
    b = Browser(TestClient(app, follow_redirects=False), engine)
    b.login("x@example.com")
    b.post("/welcome", name="Laden")
    r = b.post("/settings/ai", secret=KEY)
    assert r.status_code == 503 and "können hier noch nicht gespeichert werden" in r.text
    assert stored(engine) == []
    _wipe(engine)


def test_requests_without_an_answer_are_named_next_to_the_spending(
    browser: Factory, engine: Engine
) -> None:
    b = member(browser)
    assert "ohne Antwort" not in b.c.get("/settings").text
    with engine.begin() as c:
        c.execute(
            text(
                "insert into usage_log (id, workspace_id, created_at, role, provider, model,"
                " prompt_version, cost_usd, ok, detail) select gen_random_uuid(), id, now(),"
                " 'tagger', 'anthropic', 'm', 'v', null, false, '' from workspace"
            )
        )
    assert "Anfragen ohne Antwort in diesem Monat: 1." in b.c.get("/settings").text
