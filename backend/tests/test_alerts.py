import base64
import json
from datetime import date, time, timedelta

import httpx
import pytest
from conftest import API, code
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

from app import alerts, clock
from app import models as m
from app.config import settings

HERE, THERE, OWNER = (f"https://fcm.googleapis.com/fcm/send/{n}" for n in ("here", "there", "owner"))


@pytest.fixture
def sent(world, login, monkeypatch):
    """A phone for each shop's manager and one for the owner, and everything sent to them."""
    monkeypatch.setattr(settings, "push_key", alerts.new_key())
    alerts.signer.cache_clear()
    world.manager_b = login("manager", world.b)
    for who, endpoint in ((world.manager, HERE), (world.manager_b, THERE), (world.owner, OWNER)):
        assert who.post(f"{API}/alerts/devices", json={"endpoint": endpoint}).status_code == 200
    calls, world.answer = [], 201

    def post(url, headers, timeout):
        calls.append((url, headers))
        return httpx.Response(world.answer)

    monkeypatch.setattr(alerts.httpx, "post", post)
    world.push = lambda: (alerts.push_waiting(world.db, clock.now()), world.db.commit(), [calls.pop()[0] for _ in range(len(calls))])[2]
    world.calls = calls
    return calls


def test_only_the_shop_that_must_confirm_is_asked(world, login):
    n = world.order(qty=2)
    see = lambda c: [o["number"] for o in c.get(f"{API}/alerts").json()["orders"]]
    assert (see(world.manager), see(login("manager", world.b)), see(world.owner)) == ([n], [], [n])
    assert world.manager.get(f"{API}/alerts").json()["orders"] == [{"number": n, "shop": "Shop 1", "plants": "Plant 1 x 2"}]
    assert [c.get(f"{API}/alerts").status_code for c in (world.rider, world.customer, login("admin"))] == [403, 403, 403]
    world.staff(n, "confirm")
    assert see(world.manager) == []


def test_a_new_order_reaches_the_shop_and_the_owner_once(world, sent):
    assert world.push() == []
    world.order()
    assert (sorted(world.push()), world.push()) == ([HERE, OWNER], [])


def test_it_asks_again_every_ten_minutes_until_confirmed(world, sent):
    n = world.order()
    world.push()
    world.later(minutes=9)
    assert world.push() == []
    world.later(minutes=1)
    assert len(world.push()) == 2
    world.staff(n, "confirm")
    world.later(minutes=10)
    assert world.push() == []


def test_an_order_at_night_waits_until_the_shop_opens(world, sent, make_slot):
    world.clock_at(clock.ist(date(2027, 1, 6), time(18, 30)))
    make_slot(world.a)
    world.order()
    assert world.push() == []
    world.clock_at(clock.ist(date(2027, 1, 7), time(9)))
    assert len(world.push()) == 2


def test_a_moved_order_reaches_the_new_shop(world, sent):
    n = world.order()
    world.push()
    world.later(minutes=1)
    assert world.owner.post(f"{API}/staff/orders/{n}/move", json={"shop_id": world.b.id, "slot_id": world.slot_b.id}).status_code == 200
    assert sorted(world.push()) == [OWNER, THERE]


def test_people_who_left_and_dead_devices_get_nothing(world, sent):
    world.order()
    world.db.get(m.User, world.manager.user.id).active = False
    world.db.commit()
    world.answer = 410
    assert world.push() == [OWNER]
    assert sorted(d.endpoint for d in world.db.query(m.PushDevice)) == [HERE, THERE]


def test_turning_it_off_and_a_shared_device(world, sent):
    world.manager_b.request("DELETE", f"{API}/alerts/devices", json={"endpoint": HERE})
    assert world.count(m.PushDevice) == 3  # someone else's device stays
    world.manager_b.post(f"{API}/alerts/devices", json={"endpoint": HERE})  # another person now uses that phone
    world.owner.request("DELETE", f"{API}/alerts/devices", json={"endpoint": OWNER})
    world.order()
    assert world.push() == []


@pytest.mark.parametrize("url", ["http://fcm.googleapis.com/x", "https://127.0.0.1/x", "https://evilfcm.googleapis.com.example/x", "https://notfcm.googleapis.com.evil/x", "https://user@evil.com/fcm.googleapis.com", "nonsense"])
def test_only_real_push_services_are_ever_called(world, url):
    assert code(world.manager.post(f"{API}/alerts/devices", json={"endpoint": url})) == "bad_device"


def test_the_push_is_signed_and_says_nothing_about_the_order(world, sent):
    world.order()
    alerts.push_waiting(world.db, clock.now())
    _, headers = world.calls[0]
    token, key = headers["Authorization"].removeprefix("vapid t=").split(", k=")
    raw = lambda t: base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))
    head, claims, signature = token.split(".")
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw(key))
    s = raw(signature)
    public.verify(utils.encode_dss_signature(int.from_bytes(s[:32]), int.from_bytes(s[32:])), f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    assert json.loads(raw(claims)) == {"aud": "https://fcm.googleapis.com", "exp": int((clock.now() + timedelta(hours=12)).timestamp()), "sub": "https://testserver"}
    assert key == world.manager.get(f"{API}/alerts").json()["key"]


def test_a_push_service_that_is_down_never_holds_up_an_order(world, sent, monkeypatch):
    n = world.order()

    def down(*_, **__):
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(alerts.httpx, "post", down)
    alerts.push_waiting(world.db, clock.now())
    assert world.staff(n, "confirm").status_code == 200 and world.count(m.PushDevice) == 3


def test_the_menu_counts_only_refunds_this_person_may_decide(world, login):
    n = world.order(method="razorpay")
    world.pay(n)
    world.staff(n, "reject", reason="A plant is sold out")
    count = lambda c: c.get(f"{API}/alerts").json()["refunds"]
    assert (count(world.manager), count(login("manager", world.b)), count(world.owner)) == (1, 0, 1)
