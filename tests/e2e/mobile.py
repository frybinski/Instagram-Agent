"""375 px check (ARCHITEKTUR.md section 11). Later packages add their pages to MOBILE_PAGES;
each is visited as a logged-in owner of an empty workspace."""

from playwright.sync_api import Page

MOBILE_PAGES: list[str] = ["/", "/team", "/gibt-es-nicht", "/media", "/settings"]


def assert_mobile_ok(page: Page, url: str | None = None) -> None:
    """Checks `url`, or the page the browser is on (for pages that only a form leads to)."""
    page.set_viewport_size({"width": 375, "height": 667})
    if url:
        page.goto(url)
    url = page.url
    width = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert width[0] <= width[1], f"{url}: horizontal scrolling ({width})"
    for el in page.locator("button, nav a").all():
        if el.is_visible():
            box = el.bounding_box()
            assert box is not None and box["height"] >= 44, f"{url}: control under 44 px"
            # fixed bars do not scroll, so a control that hangs over the edge shows only here
            assert box["x"] >= 0 and box["x"] + box["width"] <= width[1], f"{url}: cut off"
