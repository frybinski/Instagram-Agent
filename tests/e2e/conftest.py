import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Page, sync_playwright
from sqlalchemy import Engine

from tests.integration.conftest import _wipe, engine, test_app  # noqa: F401  (fixture)


@pytest.fixture
def base_url(engine: Engine, tmp_path: Path) -> Iterator[str]:  # noqa: F811
    """The real app on a free local port, wired to the test database and the fake adapters."""
    _wipe(engine)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    app = test_app(engine, tmp_path, url)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield url
    server.should_exit = True
    thread.join(5)
    _wipe(engine)


@pytest.fixture
def page() -> Iterator[Page]:
    # Per test on purpose: the sync API keeps an event loop in this thread until it exits,
    # which would break the asyncio.run() calls of the worker tests.
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        yield pg
        b.close()


def sign_in(page: Page, base_url: str, email: str = "inhaber@example.com") -> None:
    """Logs in through the fake mailbox and creates the workspace "Blumenladen"."""
    page.goto(f"{base_url}/login")
    page.fill("input[name=email]", email)
    page.click("button")
    page.goto(f"{base_url}/dev/outbox")
    page.goto(re.search(r"http\S+", page.inner_text("pre")).group())  # type: ignore[union-attr]
    page.click("button")
    page.fill("input[name=name]", "Blumenladen")
    page.click("button")
