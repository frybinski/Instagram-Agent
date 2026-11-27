from fastapi.testclient import TestClient
from sqlalchemy import Engine

from postloop.adapters.fake.basics import FakeMailer
from postloop.adapters.fake.state import State
from postloop.config import Settings
from postloop.main import create_app
from postloop.wiring import NotBuiltError, build_ports


def test_outbox_only_in_fake_mode(engine: Engine) -> None:
    State(engine).clear()
    FakeMailer(engine).send("a@example.com", "Betreff-X", "Text")
    on = TestClient(create_app(Settings(fake_mode=True), engine))
    assert "Betreff-X" in on.get("/dev/outbox").text
    off = TestClient(create_app(Settings(fake_mode=False), engine))
    assert off.get("/dev/outbox").status_code == 404
    State(engine).clear()


def test_real_adapters_not_built_yet(engine: Engine) -> None:
    try:
        build_ports(Settings(fake_mode=False), engine)
    except NotBuiltError:
        return
    raise AssertionError("expected NotBuiltError")
