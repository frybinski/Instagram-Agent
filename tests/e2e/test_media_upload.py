from playwright.sync_api import FilePayload, Page

from tests.e2e.conftest import sign_in
from tests.e2e.mobile import assert_mobile_ok
from tests.integration.conftest import picture


def test_upload_script_answers_per_file_and_refreshes_the_grid(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    sign_in(page, base_url)
    page.goto(f"{base_url}/media")
    files = [(f"foto-{i}.jpg", picture((i * 80, 0, 90))) for i in range(3)]
    files += [("doppelt.jpg", files[0][1]), ("brief.txt", b"kein bild")]
    chosen: list[FilePayload] = [
        {"name": name, "mimeType": "image/jpeg", "buffer": data} for name, data in files
    ]
    page.set_input_files("input[name=files]", chosen)
    page.check("input[name=together]")
    page.click("#upload button")
    page.wait_for_function("document.querySelectorAll('#grid img').length === 3")  # no reload
    page.wait_for_function("document.querySelector('#grid img').naturalWidth > 0")  # really served
    answers = page.inner_text("#results")
    assert page.locator("#results li").count() == 5
    assert answers.count("ist jetzt in deiner Bibliothek.") == 3
    assert (
        "schon in deiner Bibliothek" in answers
        and "Diese Datei können wir nicht als Foto lesen." in answers
    )
    assert page.locator("#grid span", has_text="Serie").count() == 3  # "gehören zusammen"
    assert_mobile_ok(page)
    page.click("#grid a")
    assert "Diese Bilder gehören zusammen" in page.inner_text("main")
    assert_mobile_ok(page)
