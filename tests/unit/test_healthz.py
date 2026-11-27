from fastapi.testclient import TestClient

from postloop.main import create_app


def test_login_page() -> None:
    r = TestClient(create_app()).get("/login")
    assert r.status_code == 200 and "Anmelden" in r.text
