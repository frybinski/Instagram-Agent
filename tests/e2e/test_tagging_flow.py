import threading
from collections.abc import Callable

from playwright.sync_api import FilePayload, Page

from tests.e2e.conftest import sign_in
from tests.e2e.mobile import assert_mobile_ok
from tests.integration.conftest import picture


def worker(run_jobs: Callable[[], None]) -> None:
    """The browser's sync API holds this thread's event loop, so the jobs run in another one."""
    thread = threading.Thread(target=run_jobs)
    thread.start()
    thread.join()


def test_tag_appears_and_a_correction_survives_detecting_again(
    page: Page, base_url: str, run_jobs: Callable[[], None]
) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    sign_in(page, base_url)
    page.goto(f"{base_url}/media")
    page.set_input_files(
        "input[name=files]", {"name": "kerze.jpg", "mimeType": "image/jpeg", "buffer": picture()}
    )
    page.click("#upload button")
    page.wait_for_selector("#grid >> text=Wird gerade erkannt")  # uploaded, not tagged yet
    worker(run_jobs)
    waiting = "document.querySelector('#grid').innerText.includes('Wird gerade erkannt')"
    page.wait_for_function(f"!{waiting}")  # the tag appears by itself, no reload
    page.click("#grid a")
    other = page.eval_on_selector(
        "select[name=motif]", "s => [...s.options].find(o => !o.selected).value"
    )
    page.select_option("select[name=motif]", other)
    page.click("#tags form button")  # correct it
    corrected = page.inner_text("#tags p")
    assert "von dir festgelegt" in corrected
    page.click("text=Neu erkennen")
    worker(run_jobs)
    page.reload()
    assert page.inner_text("#tags p") == corrected  # R9: the correction stays
    assert page.input_value("select[name=motif]") == other
    assert_mobile_ok(page)


def test_what_the_user_picks_while_waiting_is_not_reset(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    sign_in(page, base_url)
    page.goto(f"{base_url}/media")
    chosen: list[FilePayload] = [
        {"name": f"kerze-{i}.jpg", "mimeType": "image/jpeg", "buffer": picture((i * 90, 0, 0))}
        for i in range(2)
    ]
    page.set_input_files("input[name=files]", chosen)
    page.click("#upload button")
    page.wait_for_selector("#grid >> text=Wird gerade erkannt")  # nothing tags them in this test
    page.check("#grid input[type=checkbox] >> nth=0")
    page.wait_for_timeout(2600)  # the grid asked the server again in the meantime
    assert page.is_checked("#grid input[type=checkbox] >> nth=0")
    page.click("#grid a")
    page.select_option("select[name=motif]", "person")
    page.wait_for_timeout(2600)
    assert page.input_value("select[name=motif]") == "person"
    page.click("#tags form button")
    assert "Person" in page.inner_text("#tags p") and "von dir festgelegt" in page.inner_text(
        "#tags p"
    )


def test_tag_arriving_while_the_page_is_open_cannot_be_saved_as_a_correction_by_accident(
    page: Page, base_url: str, run_jobs: Callable[[], None]
) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    sign_in(page, base_url)
    page.goto(f"{base_url}/media")
    page.set_input_files(
        "input[name=files]", {"name": "kerze.jpg", "mimeType": "image/jpeg", "buffer": picture()}
    )
    page.click("#upload button")
    page.wait_for_selector("#grid >> text=Wird gerade erkannt")
    page.click("#grid a")  # the detail page, still waiting
    assert page.input_value("select[name=motif]") == ""  # nothing chosen, not the first motif
    worker(run_jobs)
    waiting = "document.querySelector('#tags').innerText.includes('Wird gerade erkannt')"
    page.wait_for_function(f"!{waiting}")  # the tag arrived by itself
    page.click("#tags form button")  # "Ändern" without having chosen anything
    page.wait_for_timeout(500)
    assert "von dir festgelegt" not in page.inner_text("#tags")
    page.reload()
    assert "von dir festgelegt" not in page.inner_text("#tags")
    assert page.input_value("select[name=motif]") != ""  # now it shows what the model found
