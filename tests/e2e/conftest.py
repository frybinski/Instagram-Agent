import socket
import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn
from playwright.sync_api import Page, sync_playwright
from sqlalchemy import Engine

from postloop.config import Settings
from postloop.main import create_app
from tests.integration.conftest import _wipe, engine  # noqa: F401  (fixture)


@pytest.fixture
def base_url(engine: Engine) -> Iterator[str]:  # noqa: F811
    """The real app on a free local port, wired to the test database and the fake adapters."""
    _wipe(engine)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    app = create_app(Settings(fake_mode=True, public_base_url=url), engine)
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
