from datetime import timedelta

import pyotp
import pytest
from conftest import code, new_client, together

from app import auth, clock
from app import models as m
from app.cli import create
from app.config import Settings
from app.security import normalize_phone

PHONE = "9845012345"


@pytest.fixture
def sent_otps(monkeypatch):
    sent = []
    monkeypatch.setattr(auth, "send_otp", lambda phone, code: sent.append(code))
    return sent


def ask(c, phone=PHONE):
    return c.post("/api/v1/auth/otp", json={"phone": phone})


def verify(c, otp, phone=PHONE, **k):
    return c.post("/api/v1/auth/verify", json={"phone": phone, "code": otp} | k)


@pytest.mark.parametrize("raw", ["9845012345", "098450 12345", "+91 98450-12345"])
def test_phone_formats_are_one_account(raw):
    assert normalize_phone(raw) == "+919845012345"


@pytest.mark.parametrize("raw", ["984501234", "1234567890", "+1 984 501 2345", "abc"])
def test_bad_phone(client, raw):
    r = ask(client, raw)
    assert (r.status_code, code(r)) == (422, "bad_phone")


def test_login_and_logout(client, sent_otps):
    ask(client)
    r = verify(client, sent_otps[0])
    assert r.json()["user"]["role"] == "customer" and "token" not in r.json()
    assert "HttpOnly" in r.headers["set-cookie"] and "Secure" in r.headers["set-cookie"]
    assert client.patch("/api/v1/me", json={"name": " Ananya "}).json()["name"] == "Ananya"
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/me").status_code == 401


def test_code_works_once(client, sent_otps):
    ask(client)
    assert verify(client, sent_otps[0]).status_code == 200
    assert code(verify(new_client(), sent_otps[0])) == "code_expired"


def test_otp_locks_after_five_wrong(client, sent_otps):
    ask(client)
    wrong = "000000" if sent_otps[0] != "000000" else "111111"
    assert [code(verify(client, wrong)) for _ in range(5)] == ["wrong_code"] * 5
    assert code(verify(client, sent_otps[0])) == "code_expired"


def test_otp_expires(client, sent_otps, clock_at):
    ask(client)
    clock_at(clock.now() + timedelta(minutes=5, seconds=1))
    assert code(verify(client, sent_otps[0])) == "code_expired"


def test_sixth_otp_in_an_hour_is_429(client, sent_otps, clock_at):
    assert [ask(client).status_code for _ in range(6)] == [200] * 5 + [429]
    clock_at(clock.now() + timedelta(hours=1, seconds=1))
    assert ask(client).status_code == 200


def test_otp_limit_holds_when_asked_at_once(sent_otps):
    assert sorted(r.status_code for r in together(*[lambda: ask(new_client())] * 8)) == [200] * 5 + [429] * 3


def test_app_gets_a_token(client, sent_otps):
    ask(client)
    token = verify(client, sent_otps[0], app=True).json()["token"]
    assert new_client().get("/api/v1/me", headers={"authorization": f"Bearer {token}"}).status_code == 200


def test_owner_blocked_until_totp(client, sent_otps, clock_at):
    clock_at(now := clock.now())
    totp = pyotp.TOTP(create("owner", PHONE, "Asha"))
    ask(client)
    assert verify(client, sent_otps[0]).json()["mfa_required"] is True
    assert code(client.get("/api/v1/me")) == "mfa_required"
    assert code(client.get("/api/v1/staff")) == "mfa_required"
    good = totp.at(now)
    assert client.post("/api/v1/auth/totp", json={"code": good}).status_code == 200
    assert client.get("/api/v1/me").json()["role"] == "owner"
    assert code(client.post("/api/v1/auth/totp", json={"code": good})) == "wrong_code"  # a code works once


def test_the_second_step_can_be_switched_off(client, make_user, sent_otps, monkeypatch):
    monkeypatch.setattr(auth.settings, "authenticator", False)
    owner = make_user("owner").phone
    ask(client, owner)
    assert verify(client, sent_otps[-1], owner).json()["mfa_required"] is False
    assert client.get("/api/v1/staff").status_code == 200


def test_totp_locks_after_five_wrong(client, sent_otps, clock_at):
    clock_at(now := clock.now())
    totp = pyotp.TOTP(create("admin", PHONE, "Dev"))
    ask(client)
    verify(client, sent_otps[0])
    post = lambda c: client.post("/api/v1/auth/totp", json={"code": c})
    assert [post("nope").status_code for _ in range(5)] == [422] * 5
    assert post(totp.at(now)).status_code == 429
    clock_at(later := now + timedelta(minutes=15, seconds=1))
    assert post(totp.at(later)).status_code == 200


def test_staff_session_ends_after_12_hours(login, make_shop, clock_at):
    c = login("manager", make_shop())
    clock_at(clock.now() + timedelta(hours=12, seconds=1))
    assert c.get("/api/v1/me").status_code == 401


def test_cookie_post_from_other_origin_is_403(login):
    c = login("customer")
    for headers in ({"origin": "https://evil.example"}, {"origin": "null"}):
        assert code(c.patch("/api/v1/me", json={"name": "x"}, headers=headers)) == "bad_origin"
    del c.headers["origin"]
    assert code(c.patch("/api/v1/me", json={"name": "x"})) == "bad_origin"


def test_closed_account_cannot_log_in(client, sent_otps, db):
    db.add(m.User(phone="+91" + PHONE, role="customer", active=False))
    db.commit()
    ask(client)
    assert code(verify(client, sent_otps[0])) == "account_closed"


def test_testers_and_staff_see_their_code_only_on_a_test_server(client, make_user, make_shop, monkeypatch, sent_otps):
    asked = ask(client).json()
    assert "beta_code" not in asked and asked["sent"] is False  # no SMS company here, so the page must not say that we sent one
    monkeypatch.setattr(auth.settings, "beta_codes", True)
    shown = ask(client, "9845012399").json()["beta_code"]
    assert shown == sent_otps[-1] and verify(client, shown, "9845012399").status_code == 200
    assert ask(client, "9845012399").json()["beta_code"] == sent_otps[-1]  # now a customer
    shop = make_shop()
    for role in ("owner", "admin", "manager", "rider"):
        assert ask(client, make_user(role, shop if role in ("manager", "rider") else None).phone).json()["beta_code"] == sent_otps[-1]


def test_a_real_server_refuses_to_show_codes():
    with pytest.raises(ValueError, match="BETA_CODES"):
        Settings(env="production", beta_codes=True)
