import io
import subprocess
from pathlib import Path

import pytest
from conftest import API, code
from PIL import Image

from app import photos
from app.banner import NORMAL
from app.config import settings

URL = f"{API}/app-banner"
WORDS = {"title": "New year, new plants", "line": "Until 15 January"}
MOVIE = Path(__file__).with_name("phone.mov")  # one second, upright, HEVC with sound and a place, as from an iPhone


def sent(size=(1200, 800), mode="RGB", color="green"):
    f = io.BytesIO()
    Image.new(mode, size, color).save(f, "PNG")
    return {"file": ("b.png", f.getvalue(), "image/png")}


def shown(name):
    with Image.open(photos.path(name)) as img:
        return img.size, img.getpixel((img.width // 2, img.height // 2))


def test_the_normal_banner_is_there_until_someone_changes_it(client, login):
    assert client.get(URL).json() == NORMAL
    admin = login("admin")
    new = admin.post(URL, data=WORDS, files=sent()).json()
    assert (new["title"], new["line"], new["video"], new["ratio"]) == (*WORDS.values(), None, 1.5)
    assert client.get(URL).json() == new and shown(new["photo"])[0] == (1200, 800)
    # Only the words change. The picture stays.
    assert admin.post(URL, data={"title": " Hello ", "line": ""}).json() == new | {"title": "Hello", "line": ""}
    assert admin.delete(URL).json() == client.get(URL).json() == NORMAL
    assert admin.delete(URL).status_code == 200


@pytest.mark.parametrize("size, ratio", [((400, 1600), 0.8), ((1600, 200), 2), ((1, 900), 1)])
def test_a_picture_that_is_too_long_is_cut_evenly(login, size, ratio):
    assert login("owner").post(URL, data=WORDS, files=sent(size)).json()["ratio"] == ratio


def test_see_through_parts_become_the_orange_of_the_app(login):
    new = login("owner").post(URL, data=WORDS, files=sent(mode="RGBA", color=(0, 0, 0, 0))).json()
    r, g, b = shown(new["photo"])[1]
    assert r > 245 and 75 < g < 95 and b < 15


def test_a_phone_video_becomes_small_silent_and_without_its_place(login, client):
    with MOVIE.open("rb") as f:
        r = login("owner").post(URL, data=WORDS, files={"file": ("IMG_1.MOV", f, "video/quicktime")})
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["video"] == new["photo"] and new["ratio"] == 0.8
    file = settings.media_dir / "public" / f"{new['video']}.mp4"
    say = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format_tags", "-of", "csv=p=0", file], capture_output=True, text=True, check=True).stdout
    assert say.split()[0] == "h264,360,450" and "aac" not in say and b"12.97" not in file.read_bytes()
    assert client.get(f"/media/{new['video']}.mp4").headers["content-type"] == "video/mp4"


@pytest.mark.parametrize("data, why", [(b"hello", "bad_photo"), (b"\0\0\0\x18ftypisom" + b"x" * 99, "bad_video"), (b"\0\0\0\x18ftypheic" + b"x" * 99, "bad_photo"), (b"#EXTM3U\nfile:///etc/passwd", "bad_photo")])
def test_other_files_are_refused_and_nothing_changes(login, client, data, why):
    r = login("owner").post(URL, data=WORDS, files={"file": ("x", data)})
    assert (r.status_code, code(r)) == (422, why)
    assert client.get(URL).json() == NORMAL


def test_only_the_owner_and_the_developer(login, client, make_shop):
    for c, status in ((client, 401), (login("customer"), 403), (login("manager", make_shop()), 403)):
        assert c.post(URL, data=WORDS).status_code == c.delete(URL).status_code == status
    assert login("owner").post(URL, data={"title": "x" * 41}).status_code == 422
