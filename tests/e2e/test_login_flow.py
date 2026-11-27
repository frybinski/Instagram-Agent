import re

from playwright.sync_api import Page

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
