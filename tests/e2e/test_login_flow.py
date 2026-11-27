import re
import time

import httpx
from playwright.sync_api import Page
from sqlalchemy import Engine, event

from postloop.adapters.fake.basics import FakeMailer
from tests.e2e.mobile import MOBILE_PAGES, assert_mobile_ok


def test_login_create_workspace_and_see_overview(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    assert_mobile_ok(page, f"{base_url}/login")
    page.fill("input[name=email]", "inhaber@example.com")
    page.click("button")
    page.goto(f"{base_url}/dev/outbox")  # the fake mailbox
    page.goto(re.search(r"http\S+", page.inner_text("pre")).group())  # type: ignore[union-attr]
    page.click("button")  # "Anmelden"
    assert page.url.endswith("/welcome")
    assert_mobile_ok(page, f"{base_url}/welcome")
    page.fill("input[name=name]", "Blumenladen")
    page.click("button")
    assert page.url == f"{base_url}/"
    assert "Blumenladen" in page.inner_text("h1")
    for path in MOBILE_PAGES:
        assert_mobile_ok(page, base_url + path)
    page.goto(f"{base_url}/login/verify")  # link without its secret
    page.click("button")
    assert "Da fehlt noch eine Angabe." in page.inner_text("h1")
    assert_mobile_ok(page)


def test_login_is_saved_before_the_answer_arrives(base_url: str, engine: Engine) -> None:  # noqa: F811
    def slow(conn: object) -> None:
        time.sleep(0.3)

    with httpx.Client(base_url=base_url) as c:
        c.get("/login")
        form = {"csrf_token": c.cookies["csrf"]}
        c.post("/login", data={**form, "email": "x@example.com"})
        token = FakeMailer(engine).sent[-1].text.split("token=")[1].split()[0]
        event.listen(engine, "commit", slow)
        try:
            c.post("/login/verify", data={**form, "token": token})
            assert c.get("/").headers["location"] == "/welcome"  # not back to /login
        finally:
            event.remove(engine, "commit", slow)
