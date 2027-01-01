import io
import secrets
import warnings
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import settings
from .errors import ApiError

LARGEST, WIDTHS = 10 * 1024 * 1024, (1600, 480)
Image.MAX_IMAGE_PIXELS = 60_000_000
for folder in ("public", "private"):
    (settings.media_dir / folder).mkdir(parents=True, exist_ok=True)


def path(name: str, width: int = 1600, private: bool = False) -> Path:
    return settings.media_dir / ("private" if private else "public") / f"{name}-{width}.webp"


def _write(img: Image.Image, private: bool) -> str:
    """Saving a fresh copy drops everything hidden in the file, such as where it was taken."""
    name = secrets.token_hex(12)
    for w in WIDTHS:
        copy = img.copy()
        copy.thumbnail((w, w * 2), Image.Resampling.LANCZOS)
        copy.save(path(name, w, private), "WEBP", quality=82)
    return name


def save_photo(file: UploadFile, private: bool = False, back: str = "white", ratio: tuple[float, float] | None = None) -> str:
    """`back` shows through where a photo is see-through. `ratio` is the narrowest and widest shape allowed, width by height."""
    data = file.file.read(LARGEST + 1)
    if len(data) > LARGEST:
        raise ApiError(422, "photo_too_big", "That photo is larger than 10 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as raw:
                img = ImageOps.exif_transpose(raw).convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ApiError(422, "bad_photo", "Please choose a JPEG, PNG or WebP photo.") from None
    if ratio:
        w, h = min(img.width, round(img.height * ratio[1])), min(img.height, round(img.width / ratio[0]))
        img = ImageOps.fit(img, (max(w, 1), max(h, 1)))
    return _write(Image.alpha_composite(Image.new("RGBA", img.size, back), img).convert("RGB"), private)


def delete_photo(name: str, private: bool = False) -> None:
    for w in WIDTHS:
        path(name, w, private).unlink(missing_ok=True)
