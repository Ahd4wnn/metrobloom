"""The big picture or video at the top of the app's home page."""

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Form, UploadFile
from PIL import Image

from . import photos
from .audit import audit
from .config import settings
from .db import DB
from .errors import ApiError
from .fields import words
from .models import Setting, User
from .security import require

router = APIRouter()
Editor = Annotated[User, require("owner", "admin")]
KEY, LARGEST, SECONDS = "app_banner", 100 * 1024 * 1024, 30
# Without a photo the app shows the plants it was made with.
NORMAL = {"title": "Big plants, brought home", "line": "Across Bangalore in 24 to 72 hours", "photo": None, "video": None, "ratio": 1.5}
TALLEST, WIDEST = 0.8, 2  # width divided by height. What sticks out is cut off evenly.


def now(db) -> dict:
    row = db.get(Setting, KEY)
    return NORMAL if row is None else row.value


def _photo(file: UploadFile) -> dict:
    name = photos.save_photo(file, back="#FF5500", ratio=(TALLEST, WIDEST))
    with Image.open(photos.path(name)) as img:
        return {"photo": name, "video": None, "ratio": round(img.width / img.height, 4)}


def _ffmpeg(*args: str | Path) -> None:
    subprocess.run(  # noqa: S603
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-protocol_whitelist", "file", *map(str, args)],  # noqa: S607
        check=True, capture_output=True, timeout=150,
    )


def _video(file: UploadFile) -> dict:
    """Any phone video becomes a short, small one that every phone can play. Sound, place and date are left out."""
    if (file.size or 0) > LARGEST:
        raise ApiError(422, "video_too_big", "That video is larger than 100 MB. Please choose a shorter one.")
    with tempfile.TemporaryDirectory() as tmp:
        came, made, first = (Path(tmp) / n for n in ("came", "made.mp4", "first.png"))
        with came.open("wb") as to:
            shutil.copyfileobj(file.file, to)
        cut = f"crop='min(iw,ih*{WIDEST})':'min(ih,iw/{TALLEST})',scale='2*trunc(min(1080,iw)/2)':-2,fps=30,format=yuv420p"
        try:
            # "-f mov" so that a file made to look like a video cannot make ffmpeg open other files.
            _ffmpeg("-f", "mov", "-i", came, "-t", SECONDS, "-map", "0:v:0", "-map_metadata", "-1", "-vf", cut, "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-maxrate", "2500k", "-bufsize", "5000k", "-movflags", "+faststart", made)
            _ffmpeg("-i", made, "-frames:v", "1", first)
        except subprocess.TimeoutExpired:
            raise ApiError(422, "video_too_long", "That video took too long to prepare. Please choose a shorter one.") from None
        except subprocess.CalledProcessError:
            raise ApiError(422, "bad_video", "We could not read that video. Please choose an MP4 or MOV file.") from None
        with first.open("rb") as f:
            still = _photo(UploadFile(f, filename="first.png"))
        shutil.copyfile(made, settings.media_dir / "public" / f"{still['photo']}.mp4")
    return still | {"video": still["photo"]}


@router.get("/app-banner")
def read_banner(db: DB):
    return now(db)


@router.post("/app-banner")
def save_banner(user: Editor, db: DB, title: Annotated[words(40, 0), Form()] = "", line: Annotated[words(60, 0), Form()] = "", file: UploadFile | None = None):
    """Without a file only the words change."""
    new = now(db) | {"title": title, "line": line}
    if file:
        start = file.file.read(12)
        file.file.seek(0)
        # Videos from phones start like this. iPhone photos (HEIC) do too, and those get the message about photos.
        video = start[4:8] == b"ftyp" and start[8:12] not in (b"heic", b"heix", b"mif1", b"avif")
        new |= _video(file) if video else _photo(file)
    db.merge(Setting(key=KEY, value=new))
    audit(db, user, "banner_changed", "setting", 0, new)
    return new


@router.delete("/app-banner")
def normal_banner(user: Editor, db: DB):
    row = db.get(Setting, KEY)
    if row:
        db.delete(row)
        audit(db, user, "banner_changed", "setting", 0, NORMAL)
    return NORMAL
