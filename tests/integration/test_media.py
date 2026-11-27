import re
from collections.abc import Callable

from sqlalchemy import Engine, text

from tests.integration.conftest import Browser, picture

Factory = Callable[[], Browser]
DUPLICATE = "Dieses Bild ist schon in deiner Bibliothek."


def member(browser: Factory, email: str = "inhaber@example.com", shop: str = "Laden") -> Browser:
    b = browser()
    b.login(email)
    b.post("/welcome", name=shop)
    return b


def count(engine: Engine, table: str = "media_asset") -> int:
    with engine.connect() as c:
        return int(c.execute(text(f"select count(*) from {table}")).scalar_one())


def ids(page: str) -> list[str]:
    return re.findall(r'href="/media/([0-9a-f-]{36})"><img', page)


def test_twenty_pictures_at_once_with_one_duplicate(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    files = [(f"foto-{i}.jpg", picture((i * 12, 60, 200))) for i in range(19)]
    files.append(("noch-einmal.jpg", files[0][1]))  # the same file under another name
    page = b.upload(*files).text
    assert count(engine) == 19 and len(ids(page)) == 19
    assert page.count(DUPLICATE) == 1 and page.count("ist jetzt in deiner Bibliothek.") == 19
    again = b.upload(files[3]).text  # a later upload of a known picture: hint with a link to it
    assert DUPLICATE in again and "Bild ansehen" in again and count(engine) == 19


def test_bad_file_does_not_stop_the_others(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    page = b.upload(("brief.txt", b"kein bild"), ("klein.jpg", picture(size=(100, 100))),
                    ("gut.png", picture(fmt="PNG"))).text  # fmt: skip
    assert (
        "Diese Datei können wir nicht als Foto lesen." in page
        and "Dieses Bild ist zu klein." in page
    )
    assert count(engine) == 1 and len(ids(page)) == 1


def test_picture_files_are_served_and_detail_page_shows_the_picture(browser: Factory) -> None:
    b = member(browser)
    page = b.upload(("kerze.jpg", picture(size=(800, 600)))).text
    thumb = re.search(r'<img src="([^"]+thumb.jpg[^"]*)"', page).group(1)  # type: ignore[union-attr]
    r = b.c.get(thumb)
    assert r.status_code == 200 and r.content[:2] == b"\xff\xd8"
    detail = b.c.get(f"/media/{ids(page)[0]}").text
    assert "kerze.jpg" in detail and "800 × 600 Bildpunkte" in detail and "original.jpg" in detail


def test_series_at_upload_later_and_dissolve(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    three = [(f"s{i}.jpg", picture((0, i * 40, 0))) for i in range(3)]
    page = b.upload(*three, together="1").text
    assert page.count(">Serie<") == 3 and count(engine, "media_series") == 1
    detail = b.c.get(f"/media/{ids(page)[0]}").text
    assert "Diese Bilder gehören zusammen" in detail and len(ids(detail)) == 3
    series = re.search(r"/media/series/([0-9a-f-]{36})/dissolve", detail).group(1)  # type: ignore[union-attr]
    b.post(f"/media/series/{series}/dissolve")
    page = b.c.get("/media").text
    assert ">Serie<" not in page and count(engine, "media_series") == 0
    two = ids(page)[:2]  # formed later from the grid
    b.c.post("/media/series", data={"csrf_token": b.c.cookies["csrf"], "asset_ids": two})
    assert b.c.get("/media").text.count(">Serie<") == 2
    b.c.post("/media/series", data={"csrf_token": b.c.cookies["csrf"], "asset_ids": two[:1]})
    assert count(engine, "media_series") == 1  # one picture alone is no series


def test_delete_removes_picture_and_files(browser: Factory, engine: Engine) -> None:
    b = member(browser)
    page = b.upload(("weg.jpg", picture())).text
    thumb = re.search(r'<img src="([^"]+thumb.jpg[^"]*)"', page).group(1)  # type: ignore[union-attr]
    assert b.post(f"/media/{ids(page)[0]}/delete").status_code == 303
    assert count(engine) == 0 and b.c.get(thumb).status_code == 404
    assert "weg.jpg" not in b.c.get("/media").text
    with engine.connect() as c:
        actions = c.execute(text("select action from audit_log")).scalars().all()
    assert "media.deleted" in actions


def test_other_workspace_can_neither_see_nor_fetch_nor_change(
    browser: Factory, engine: Engine
) -> None:
    a = member(browser, "a@example.com", "Laden A")
    page = a.upload(("a1.jpg", picture("red")), ("a2.jpg", picture("blue"))).text
    thumb = re.search(r'<img src="([^"]+thumb.jpg[^"]*)"', page).group(1)  # type: ignore[union-attr]
    first, second = ids(page)
    b = member(browser, "b@example.com", "Laden B")
    assert "a1.jpg" not in b.c.get("/media").text
    assert b.c.get(f"/media/{first}").status_code == 404
    assert b.c.get(thumb).status_code == 404  # a guessed or copied link
    # climbing out of the own folder into theirs: sent encoded, or the client would tidy it away
    own = re.search(r'href="/media/([0-9a-f-]{36})"', b.upload(("b1.jpg", picture("green"))).text)
    mine = b.c.get("/media").text.split("/fake-files/ws/")[1].split("/")[0]
    theirs = thumb.split("/fake-files/ws/")[1].split("?")[0]
    assert own and b.c.get(f"/fake-files/ws/{mine}/%2e%2e/{theirs}").status_code == 404
    assert browser().c.get(thumb).status_code == 303  # not logged in
    assert b.post(f"/media/{first}/delete").status_code == 404
    form = {"csrf_token": b.c.cookies["csrf"], "asset_ids": [first, second]}
    b.c.post("/media/series", data=form)
    assert count(engine) == 3 and count(engine, "media_series") == 0
    assert a.c.get(thumb).status_code == 200
    assert b.upload(("a1.jpg", picture("red"))).text.count(DUPLICATE) == 0  # no duplicate across


def test_upload_script_gets_one_answer_per_file(browser: Factory) -> None:
    b = member(browser)
    part = b.upload(("eins.jpg", picture()), partial="1").text
    assert part.strip().startswith("<li") and "data-asset-id=" in part and "<html" not in part


def test_duplicate_hint_never_points_into_another_workspace(browser: Factory) -> None:
    a = member(browser, "a@example.com", "Laden A")
    theirs = ids(a.upload(("gleich.jpg", picture("red"))).text)[0]
    b = member(browser, "b@example.com", "Laden B")
    mine = ids(b.upload(("gleich.jpg", picture("red"))).text)[0]  # same file, own copy
    again = b.upload(("gleich.jpg", picture("red"))).text
    assert DUPLICATE in again and f"/media/{mine}" in again and theirs not in again


def test_series_of_another_workspace_cannot_be_dissolved(browser: Factory, engine: Engine) -> None:
    a = member(browser, "a@example.com", "Laden A")
    a.upload(("s1.jpg", picture("red")), ("s2.jpg", picture("blue")), together="1")
    with engine.connect() as c:
        series = c.execute(text("select id from media_series")).scalar_one()
    b = member(browser, "b@example.com", "Laden B")
    b.post(f"/media/series/{series}/dissolve")
    assert count(engine, "media_series") == 1 and a.c.get("/media").text.count(">Serie<") == 2


def test_file_route_answers_not_found_for_anything_that_is_no_file(browser: Factory) -> None:
    b = member(browser)
    page = b.upload(("kerze.jpg", picture())).text
    thumb = re.search(r'<img src="([^"]+thumb.jpg)[^"]*"', page).group(1)  # type: ignore[union-attr]
    folder = thumb.rsplit("/", 1)[0]
    for path in (folder, folder + "/", thumb + "/x", folder + "/" + "n" * 300):
        assert b.c.get(path).status_code == 404, path
