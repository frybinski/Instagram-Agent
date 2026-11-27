import socket
from pathlib import Path

import httpx
import pytest
from sqlalchemy import make_url

from postloop.config import Settings, get_settings
from postloop.db.session import get_engine
from tests.integration.conftest import TEST_DB


def test_real_address_is_blocked() -> None:
    with pytest.raises(RuntimeError, match="network blocked"):
        socket.create_connection(("93.184.216.34", 80), timeout=1)


def test_loopback_proxy_does_not_carry_requests_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    for url in ("http://93.184.216.34/", "https://93.184.216.34/"):
        with pytest.raises(RuntimeError, match="network blocked"):
            httpx.get(url, timeout=1)


def test_proxy_handed_to_a_client_is_blocked_as_well(monkeypatch: pytest.MonkeyPatch) -> None:
    # e.g. a client built at import time, before the guard cleared the proxy variables
    monkeypatch.setattr("tests.conftest.PROXY_PORTS", {9})
    with httpx.Client(proxy="http://127.0.0.1:9") as client:
        with pytest.raises(RuntimeError, match="network blocked"):
            client.get("http://93.184.216.34/")


def test_tests_ignore_the_developers_environment(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("FAKE_MODE=0\nDRY_RUN=0\nDATABASE_URL=postgresql+psycopg://x:x@localhost/real\n")
    for s in (Settings(_env_file=env), get_settings()):  # type: ignore[call-arg]
        assert s.fake_mode and s.dry_run and s.database_url == TEST_DB
    assert get_engine().url.database == make_url(TEST_DB).database
