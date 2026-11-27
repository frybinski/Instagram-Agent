from fastapi.testclient import TestClient

from postloop.main import create_app


def test_home() -> None:
    r = TestClient(create_app()).get("/")
    assert r.status_code == 200 and "Willkommen" in r.text
