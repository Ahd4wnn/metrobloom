import json

import httpx
import pytest
from conftest import API
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import clock, firebase, messages
from app import models as m
from app.config import settings

GONE = {"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}


@pytest.fixture
def google(world, tmp_path, monkeypatch):
    """The customer's phone, and everything sent to Google."""
    pem = rsa.generate_private_key(65537, 2048).private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    file = tmp_path / "key.json"
    file.write_text(json.dumps({"client_email": "us@test", "private_key": pem.decode(), "project_id": "metro-test"}))
    monkeypatch.setattr(settings, "firebase_key", str(file))
    firebase.key.cache_clear()
    monkeypatch.setattr(firebase, "_held", ("", 0))
    world.sent, world.passes, world.answer = [], 0, lambda token: (200, {})

    def post(url, **k):
        request = httpx.Request("POST", url)
        if url == firebase.TOKEN_URL:
            world.passes += 1
            return httpx.Response(200, json={"access_token": "pass", "expires_in": 3600}, request=request)
        assert (url, k["headers"]) == ("https://fcm.googleapis.com/v1/projects/metro-test/messages:send", {"Authorization": "Bearer pass"})
        message = k["json"]["message"]
        world.sent.append(message)
        code, body = world.answer(message["token"])
        return httpx.Response(code, json=body, request=request)

    monkeypatch.setattr(firebase.httpx, "post", post)
    world.go = lambda: (world.sent.clear(), messages.send_due_messages(world.db, clock.now()), [(s["token"], s["notification"]["title"]) for s in world.sent])[2]
    assert world.customer.post(f"{API}/me/phone", json={"token": "phone-1"}).json() == {"ok": True}
    yield world
    firebase.key.cache_clear()


def test_each_step_of_an_order_reaches_the_phone(google):
    n = google.order()
    assert google.go() == [("phone-1", "We have your order")]
    google.staff(n, "confirm")
    assert google.go() == [("phone-1", "Your order is confirmed")]
    assert google.sent[0]["android"]["notification"] == {"channel_id": "updates", "tag": n}
    assert google.sent[0]["data"] == {"order": n}  # pressing it opens the order
    assert google.passes == 1  # one pass is good for an hour


def test_google_never_learns_who_or_the_code(google):
    n = google.out()
    code = google.row(n).delivery_code
    google.go()
    kept = [x.params for x in google.db.query(m.Message).filter_by(app=True)]
    assert len(kept) == 3 and all(code not in json.dumps(x) for x in (kept, google.sent)) and "rider" not in json.dumps(kept)


def test_logging_out_ends_the_updates(google):
    google.order()
    assert google.customer.post(f"{API}/auth/logout").status_code == 200
    google.db.expire_all()
    assert google.go() == [] and google.count(m.AppPhone) == 0


def test_a_phone_belongs_to_the_last_person_who_logged_in(google, login):
    other = login("customer")
    assert other.post(f"{API}/me/phone", json={"token": "phone-1"}).status_code == 200
    google.order()
    assert google.go() == [] and google.count(m.AppPhone) == 1


def test_a_phone_without_the_app_is_forgotten(google):
    google.answer = lambda _: (404, GONE)
    google.order()
    assert google.go() == [("phone-1", "We have your order")] and google.count(m.AppPhone) == 0
    assert {x.status for x in google.db.query(m.Message)} == {"sent"}


def test_trouble_at_google_is_tried_again_and_whatsapp_still_goes(google):
    google.answer = lambda _: (503, {})
    google.order()
    google.go()
    assert {(x.app, x.status) for x in google.db.query(m.Message)} == {(False, "sent"), (True, "queued")}
    google.answer = lambda _: (200, {})
    google.later(minutes=1)
    assert google.go() == [("phone-1", "We have your order")]


def test_without_a_login_or_a_key_nothing_is_kept(google, client, monkeypatch):
    assert client.post(f"{API}/me/phone", json={"token": "x"}).status_code == 401
    monkeypatch.setattr(settings, "firebase_key", "none")
    firebase.key.cache_clear()
    google.order()
    assert google.db.query(m.Message).filter_by(app=True).count() == 0


def test_every_app_text_has_its_words():
    for template, text in firebase.APP.items():
        assert all(t.format(**dict.fromkeys(messages.TEMPLATES[template][1], "x")) for t in text)
