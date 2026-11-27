import logging

from fastapi.testclient import TestClient

from postloop.main import create_app


def test_login_page() -> None:
    r = TestClient(create_app()).get("/login")
    assert r.status_code == 200 and "Anmelden" in r.text


def test_login_secret_is_not_logged() -> None:
    seen: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: seen.append(record.getMessage())  # type: ignore[method-assign]
    log = logging.getLogger("uvicorn.access")  # create_app's module installed the filter
    log.addHandler(handler)
    try:
        log.warning(
            '%s - "%s %s HTTP/%s" %d', "1.2.3.4:5", "GET", "/login/verify?token=aB-_9", "1.1", 200
        )
    finally:
        log.removeHandler(handler)
    assert seen == ['1.2.3.4:5 - "GET /login/verify?token=*** HTTP/1.1" 200']
