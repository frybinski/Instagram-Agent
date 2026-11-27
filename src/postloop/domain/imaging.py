"""Turns any uploaded file into a clean JPEG (SPEC section 4: Instagram takes only JPEG)."""

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from postloop.domain.errors import UserFacingError

register_heif_opener()

FORMATS = ["JPEG", "PNG", "WEBP", "HEIF"]  # recognised by content, never by file name
MAX_BYTES = 25 * 1024 * 1024
MAX_PIXELS = 50_000_000  # phone cameras reach 50 megapixels; decoding one takes up to 0.8 GB
MAX_EDGE = 4096
MIN_EDGE = 320
THUMB_EDGE = 480
SRGB = ImageCms.createProfile("sRGB")


@dataclass(frozen=True)
class NormalizedImage:
    jpeg: bytes
    width: int
    height: int
    sha256: str  # of the original file, for duplicate detection


def _jpeg(img: Image.Image) -> bytes:
    img.info.clear()  # no EXIF, location, comment or colour profile leaves with the picture
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, optimize=True)
    return out.getvalue()


def _to_srgb(img: Image.Image) -> Image.Image:
    icc = img.info.get("icc_profile")
    if icc and img.mode in ("RGB", "CMYK", "L"):
        try:
            img = ImageCms.profileToProfile(img, io.BytesIO(icc), SRGB, outputMode="RGB") or img
        except ImageCms.PyCMSError:
            pass  # unusable profile: plain conversion below
    return img.convert("RGB")


def normalize(data: bytes) -> NormalizedImage:
    large = UserFacingError("image.large.what", "image.large.tried", "image.large.todo")
    if len(data) > MAX_BYTES:
        raise large
    try:
        img: Image.Image = Image.open(io.BytesIO(data), formats=FORMATS)  # reads the header only
    except UnidentifiedImageError:
        raise UserFacingError("image.type.what", "image.type.tried", "image.type.todo") from None
    except Image.DecompressionBombError:
        raise large from None
    except Exception as exc:  # a file cut off or damaged in its header
        raise UserFacingError(
            "image.broken.what", "image.broken.tried", "image.broken.todo", repr(exc)
        ) from None
    if img.width * img.height > MAX_PIXELS:  # before decoding: a small file can unpack to gigabytes
        raise large
    try:
        img = ImageOps.exif_transpose(img)  # decodes the whole file, so damage shows here
        if img.mode.startswith("I"):  # 16 or 32 bit grey: scale down, or everything turns white
            img = img.point(lambda value: value / 256).convert("L")
        if img.has_transparency_data:
            rgba = img.convert("RGBA")
            img = Image.new("RGB", rgba.size, "white")
            img.paste(rgba, mask=rgba.getchannel("A"))
            img.info = rgba.info  # keeps the colour profile for the next step
        img = _to_srgb(img)
    except Exception as exc:  # whatever a broken or hostile file makes the decoder raise
        raise UserFacingError(
            "image.broken.what", "image.broken.tried", "image.broken.todo", repr(exc)
        ) from None
    if min(img.size) < MIN_EDGE:
        raise UserFacingError("image.small.what", "image.small.tried", "image.small.todo")
    img.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)  # only ever shrinks
    return NormalizedImage(_jpeg(img), img.width, img.height, hashlib.sha256(data).hexdigest())


def thumbnail(jpeg: bytes, edge: int = THUMB_EDGE) -> bytes:
    """Preview for the library, made from the JPEG that normalize() returned."""
    img = Image.open(io.BytesIO(jpeg), formats=["JPEG"])
    img.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    return _jpeg(img)
