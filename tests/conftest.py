import asyncio
import os
import socket
from collections.abc import Callable, Iterator
from urllib.parse import urlsplit

import pytest
from cryptography.fernet import Fernet

# Before any postloop import, because settings are cached on import: tests always run against the
# stand-ins and the test database, whatever the developer's environment or .env says (R3).
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postloop:postloop@localhost/postloop_test"
)
os.environ["FAKE_MODE"] = os.environ["DRY_RUN"] = "1"
os.environ["MASTER_KEY"] = Fernet.generate_key().decode()  # a fresh one per test run
# Ports of the proxies this environment configures (cloud sessions have one on loopback). The guard
# below refuses them, so no client gets out through them, however and whenever it was built.
PROXY_PORTS = {
    urlsplit(value).port
    for name, value in os.environ.items()
    if name.lower() in ("http_proxy", "https_proxy", "all_proxy")
}

from procrastinate.testing import InMemoryConnector  # noqa: E402

from postloop.jobs.app import queue  # noqa: E402

_real_connect = socket.socket.connect


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[None]:
    """R3: tests may only reach loopback (the local test database); live tests are exempt."""
    if request.node.get_closest_marker("live"):
        yield
        return

    def guarded(self: socket.socket, address: object) -> None:
        host, port = address[:2] if isinstance(address, tuple) else (address, None)
        local = host in ("127.0.0.1", "::1", "localhost", "testserver")
        if self.family != socket.AF_UNIX and (not local or port in PROXY_PORTS):
            raise RuntimeError(f"network blocked in tests: {address!r}")
        _real_connect(self, address)  # type: ignore[arg-type]

    monkeypatch.setattr(socket.socket, "connect", guarded)
    # A proxy listening on loopback (cloud sessions have one) would carry requests past the guard.
    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setenv("no_proxy", "*")
    yield


@pytest.fixture(autouse=True)
def run_jobs() -> Iterator[Callable[[], None]]:
    """Queue in memory for every test: code defers tasks as usual, nothing runs by itself. Ask
    for this fixture and call it to run everything that is waiting (and the periodic tasks)."""
    connector = InMemoryConnector()
    with queue.replace_connector(connector) as q:

        def run() -> None:
            asyncio.run(q.run_worker_async(wait=False, install_signal_handlers=False))
            connector.notify_channels = []  # the stopped worker no longer listens for new jobs

        yield run
