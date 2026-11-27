from playwright.sync_api import Page

from tests.e2e.conftest import sign_in
from tests.e2e.mobile import assert_mobile_ok


def test_connecting_instagram_on_a_phone(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    sign_in(page, base_url)
    assert_mobile_ok(page, f"{base_url}/settings")

    page.click("text=Instagram verbinden")
    page.wait_for_url("**/dev/instagram-login**")  # where Meta's page would be
    assert_mobile_ok(page)
    page.click("text=Abbrechen")
    assert "Instagram ist nicht verbunden." in page.inner_text("main")
    assert_mobile_ok(page)

    page.goto(f"{base_url}/settings")
    page.click("text=Instagram verbinden")
    page.fill("input[name=account]", "blumenladen_am_markt")
    page.click("button:text-is('Erlauben')")
    page.wait_for_url(f"{base_url}/settings")
    assert "Verbunden mit @blumenladen_am_markt" in page.inner_text("main")
    page.wait_for_function("document.querySelector('main img').naturalWidth > 0")  # picture served
    assert_mobile_ok(page)

    page.click("text=Trennen")
    page.wait_for_selector("text=Instagram verbinden")
    assert "Verbunden mit" not in page.inner_text("main")
