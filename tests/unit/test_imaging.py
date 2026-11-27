import hashlib
import io

import pytest
from PIL import Image, ImageCms, ImageDraw

from postloop.domain.errors import UserFacingError
from postloop.domain.imaging import MAX_BYTES, normalize, thumbnail

T = Image.Transpose
# What must be done to an upright picture so that a viewer applying EXIF orientation n shows it
# upright again (EXIF 2.3, tag 0x0112).
STORED_AS = {
    1: None,
    2: T.FLIP_LEFT_RIGHT,
    3: T.ROTATE_180,
    4: T.FLIP_TOP_BOTTOM,
    5: T.TRANSPOSE,
    6: T.ROTATE_90,
    7: T.TRANSVERSE,
    8: T.ROTATE_270,
}


def upright(size: tuple[int, int] = (640, 480)) -> Image.Image:
    """Blue picture whose top-left quarter is red."""
    img = Image.new("RGB", size, "blue")
    ImageDraw.Draw(img).rectangle((0, 0, size[0] // 2, size[1] // 2), fill="red")
    return img


def encode(img: Image.Image, fmt: str = "JPEG", orientation: int = 1, **save: object) -> bytes:
    stored = img.transpose(STORED_AS[orientation]) if STORED_AS[orientation] is not None else img  # type: ignore[arg-type]
    exif = Image.Exif()
    exif[0x0112] = orientation
    out = io.BytesIO()
    # as bytes: only then the HEIF writer stores the rotation the way phones do (irot box)
    stored.save(out, fmt, exif=exif.tobytes(), **save)
    return out.getvalue()


def is_upright(jpeg: bytes, size: tuple[int, int]) -> bool:
    img = Image.open(io.BytesIO(jpeg))
    r, g, b = img.getpixel((10, 10))  # type: ignore[misc]
    r2, g2, b2 = img.getpixel((size[0] - 10, size[1] - 10))  # type: ignore[misc]
    return img.format == "JPEG" and img.size == size and r > 200 > 100 > b and b2 > 200 > 100 > r2


@pytest.mark.parametrize("orientation", range(1, 9))
def test_exif_rotation_is_applied(orientation: int) -> None:
    n = normalize(encode(upright(), orientation=orientation))
    assert (n.width, n.height) == (640, 480) and is_upright(n.jpeg, (640, 480))


def test_portrait_heic_comes_out_upright_as_jpeg() -> None:
    data = encode(upright((480, 640)), "HEIF", orientation=6)  # phone held upright
    n = normalize(data)
    assert (n.width, n.height) == (480, 640) and is_upright(n.jpeg, (480, 640))
    assert n.jpeg[:2] == b"\xff\xd8" and n.sha256 == hashlib.sha256(data).hexdigest()


def test_webp_is_accepted() -> None:
    assert is_upright(normalize(encode(upright(), "WEBP", lossless=True)).jpeg, (640, 480))


def test_transparency_becomes_white() -> None:
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((200, 0, 400, 400), fill=(0, 128, 0, 255))
    out = Image.open(io.BytesIO(normalize(encode(img, "PNG")).jpeg))
    assert out.mode == "RGB"
    assert min(out.getpixel((50, 200))) > 240  # type: ignore[arg-type]
    r, g, b = out.getpixel((350, 200))  # type: ignore[misc]
    assert g > 100 > r and g > 100 > b


def test_cmyk_jpeg_becomes_rgb() -> None:
    out = Image.open(
        io.BytesIO(normalize(encode(Image.new("CMYK", (400, 400), (0, 255, 255, 0)))).jpeg)
    )
    r, g, b = out.getpixel((200, 200))  # type: ignore[misc]
    assert out.mode == "RGB" and r > 200 and g < 80 and b < 80


def test_metadata_and_colour_profile_are_removed() -> None:
    exif = Image.Exif()
    exif[0x010F] = "Geheime-Kamera"
    exif.get_ifd(0x8825)[2] = (49.0, 0.0, 0.0)  # GPS latitude
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    raw = io.BytesIO()
    upright().save(raw, "JPEG", exif=exif, icc_profile=profile, comment=b"Notiz-im-Bild")
    assert b"Geheime-Kamera" in raw.getvalue() and b"Notiz-im-Bild" in raw.getvalue()
    for jpeg in (normalize(raw.getvalue()).jpeg, thumbnail(normalize(raw.getvalue()).jpeg)):
        out = Image.open(io.BytesIO(jpeg))
        assert (
            len(out.getexif()) == 0 and "icc_profile" not in out.info and "comment" not in out.info
        )
        assert b"Geheime-Kamera" not in jpeg and b"Notiz-im-Bild" not in jpeg


def test_long_edge_is_limited_and_thumbnail_is_small() -> None:
    n = normalize(encode(upright((5000, 1000))))
    assert (n.width, n.height) == (4096, 819)
    assert Image.open(io.BytesIO(thumbnail(n.jpeg))).size == (480, 96)


@pytest.mark.parametrize(
    ("data", "key"),
    [
        (b"das ist kein bild", "image.type.what"),
        (encode(upright(), "GIF"), "image.type.what"),  # only the four photo formats
        (encode(upright())[:2000], "image.broken.what"),
        (encode(upright((300, 800))), "image.small.what"),
        (b"\xff" * (MAX_BYTES + 1), "image.large.what"),
    ],
)
def test_unusable_files_get_an_understandable_error(data: bytes, key: str) -> None:
    with pytest.raises(UserFacingError) as err:
        normalize(data)
    assert err.value.what == key


def test_comment_is_removed_even_without_a_colour_profile() -> None:
    raw = io.BytesIO()
    upright().save(raw, "JPEG", comment=b"Notiz-im-Bild")
    assert b"Notiz-im-Bild" in raw.getvalue()
    assert b"Notiz-im-Bild" not in normalize(raw.getvalue()).jpeg


def test_small_file_with_too_many_pixels_is_refused_before_decoding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    out = io.BytesIO()
    Image.new("L", (8000, 7000)).save(out, "PNG")  # 56 megapixels in a few kilobytes
    assert len(out.getvalue()) < 200_000
    monkeypatch.setattr(
        "postloop.domain.imaging.ImageOps.exif_transpose", lambda img: 1 / 0
    )  # never decoded
    with pytest.raises(UserFacingError) as err:
        normalize(out.getvalue())
    assert err.value.what == "image.large.what"


@pytest.mark.parametrize("crash", [TypeError("bad tag"), __import__("struct").error("short")])
def test_whatever_the_decoder_raises_becomes_damaged(
    monkeypatch: pytest.MonkeyPatch, crash: Exception
) -> None:
    def broken(img: object) -> None:
        raise crash  # as a few files with damaged rotation data do

    monkeypatch.setattr("postloop.domain.imaging.ImageOps.exif_transpose", broken)
    with pytest.raises(UserFacingError) as err:
        normalize(encode(upright()))
    assert err.value.what == "image.broken.what"


def test_sixteen_bit_grey_keeps_its_brightness() -> None:
    out = io.BytesIO()
    Image.new("I;16", (400, 400), 0x2000).save(out, "PNG")  # dark grey, an eighth of full scale
    r, g, b = Image.open(io.BytesIO(normalize(out.getvalue()).jpeg)).getpixel((200, 200))  # type: ignore[misc]
    assert 25 <= r <= 40 and r == g == b


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_file_cut_off_anywhere_is_an_understandable_error(fmt: str) -> None:
    whole = encode(upright(), fmt)
    for cut in sorted({*range(1, 200, 7), *range(200, len(whole), max(1, len(whole) // 40))}):
        with pytest.raises(UserFacingError):  # never anything else: the upload must go on
            normalize(whole[:cut])
