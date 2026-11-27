import asyncio
import socket
from collections.abc import Callable, Iterator

import pytest
from procrastinate.testing import InMemoryConnector

from postloop.jobs.app import queue

_real_connect = socket.socket.connect


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[None]:
    """R3: tests may only reach loopback (the local test database); live tests are exempt."""
    if request.node.get_closest_marker("live"):
        yield
        return

    def guarded(self: socket.socket, address: object) -> None:
        host = address[0] if isinstance(address, tuple) else address
        if self.family != socket.AF_UNIX and host not in (
            "127.0.0.1",
            "::1",
            "localhost",
            "testserver",
        ):
            raise RuntimeError(f"network blocked in tests: {address!r}")
        _real_connect(self, address)  # type: ignore[arg-type]

    monkeypatch.setattr(socket.socket, "connect", guarded)
    yield


@pytest.fixture
def run_jobs() -> Iterator[Callable[[], None]]:
    """Queue in memory: defer tasks as usual, call the returned function to run them all now."""
    with queue.replace_connector(InMemoryConnector()) as q:
        yield lambda: asyncio.run(q.run_worker_async(wait=False, install_signal_handlers=False))
