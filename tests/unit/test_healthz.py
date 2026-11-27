from fastapi.testclient import TestClient

from postloop.main import create_app


def test_healthz_and_home() -> None:
    c = TestClient(create_app())
    assert c.get("/healthz").json() == {"status": "ok"}
    r = c.get("/")
    assert r.status_code == 200 and "Willkommen" in r.text
