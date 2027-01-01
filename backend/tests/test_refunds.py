import io
from datetime import timedelta

import pytest
from conftest import API, code, together
from PIL import Image
from sqlalchemy import text

from app import clock, photos
from app import models as m
from app.refunds import reconcile_refunds


def picture():
    f = io.BytesIO()
    Image.new("RGB", (400, 400), "brown").save(f, "JPEG")
    return {"photo": ("p.jpg", f.getvalue(), "image/jpeg")}


@pytest.fixture
def number(world):
    n = world.order(method="razorpay")
    world.pay(n)
    return world.delivered(n)


def ask(world, number, **k):
    return world.customer.post(f"{API}/orders/{number}/refund-request", data={"reason": "Broken"}, files=picture(), **k)


def approve(world, paise=50000, refund=1, who=None, **k):
    return (who or world.owner).post(f"{API}/refunds/{refund}/approve", json={"amount_paise": paise} | k)


def test_customer_asks_and_owner_approves(world, number, login):
    assert ask(world, number).json()["refunds"][0]["status"] == "requested"
    assert code(ask(world, number)) == "refund_closed"
    r = approve(world, 30000)
    assert (r.json()["status"], r.json()["amount_paise"], world.count(m.Message, template="order_refunded")) == ("paid", 30000, 1)


def test_photo_is_private(world, number, login, client):
    ask(world, number)
    url = f"{API}/refunds/1/photo"
    assert [c.get(url).status_code for c in (world.owner, world.manager, login("manager", world.b), world.customer, world.rider, client)] == [200, 200, 403, 403, 403, 401]
    name = world.row(number).refunds[0].photo
    assert client.get(f"/media/{name}-1600.webp").status_code == 404


def test_24_hours_to_ask(world, number):
    world.later(hours=24, minutes=1)
    assert code(ask(world, number)) == "refund_closed"


def test_approving_twice_sends_money_once(world, number):
    ask(world, number)
    codes = together(lambda: approve(world).status_code, lambda: approve(world).status_code)
    assert (sorted(codes), world.razorpay.calls.count("refund")) == ([200, 409], 1)


def test_never_more_than_was_paid(world, number):
    want = lambda paise: world.staff(number, "refund-request", amount_paise=paise, reason="Broken pot")
    assert code(want(50001)) == "too_much"
    want(30000), want(30000)
    assert approve(world, 30000, 1).status_code == 200
    assert code(approve(world, 30000, 2)) == "too_much"
    assert approve(world, 20000, 2).status_code == 200


def test_lost_answer_is_looked_up_not_sent_again(world, number):
    ask(world, number)
    world.razorpay.lost = True
    assert approve(world).json()["status"] == "processing"
    world.razorpay.lost = False
    world.later(minutes=3)
    reconcile_refunds(world.db, clock.now())
    assert (world.row(number).refunds[0].status, world.razorpay.calls.count("refund")) == ("paid", 1)


def test_refund_that_never_arrived_is_sent_again(world, number):
    ask(world, number)
    world.razorpay.down = True
    assert approve(world).json()["status"] == "processing"
    world.razorpay.down = False
    reconcile_refunds(world.db, clock.now())  # too soon
    assert world.row(number).refunds[0].status == "processing"
    reconcile_refunds(world.db, clock.now() + timedelta(minutes=3))
    assert (world.row(number).refunds[0].status, len(world.razorpay.refunds)) == ("paid", 1)


def test_slow_refund_then_failed_comes_back_to_the_owner(world, number):
    ask(world, number)
    world.razorpay.refund_status = "pending"
    assert approve(world).json()["status"] == "processing"
    next(iter(world.razorpay.refunds.values()))[0]["status"] = "failed"
    reconcile_refunds(world.db, clock.now() + timedelta(minutes=3))
    r = world.row(number).refunds[0]
    assert r.status == "requested" and "Razorpay" in r.decision_reason
    assert approve(world, reference="UPI 1234").json()["status"] == "paid"
    assert world.razorpay.calls.count("refund") == 1


def test_refused_refund_comes_back_with_the_reason(world, number):
    ask(world, number)
    world.razorpay.refuse = "Not enough balance"
    r = approve(world).json()
    assert r["status"] == "requested" and "Not enough balance" in r["decision_reason"]


def test_cash_refund_needs_a_reference(world):
    n = world.delivered()
    ask(world, n)
    assert code(approve(world)) == "needs_reference"
    assert approve(world, reference="UPI 1234").json()["status"] == "paid"
    assert "refund" not in world.razorpay.calls


def test_declined_with_a_reason(world, number):
    ask(world, number)
    assert world.owner.post(f"{API}/refunds/1/decline", json={"reason": "The photo shows another plant"}).status_code == 200
    seen = world.customer.get(f"{API}/orders/{number}").json()["refunds"][0]
    assert (seen["status"], seen["decision_reason"]) == ("declined", "The photo shows another plant")


def test_account_waits_for_open_orders(world):
    world.order()
    assert code(world.customer.delete(f"{API}/me")) == "still_open"


def test_deleting_an_account_removes_every_trace(world, number, db):
    phone = world.customer.user.phone
    ask(world, number)
    approve(world)
    photo = world.row(number).refunds[0].photo
    assert world.customer.delete(f"{API}/me").status_code == 200
    assert world.customer.get(f"{API}/me").status_code == 401
    assert not photos.path(photo, private=True).exists()
    world.db.rollback()
    for table in m.Base.metadata.sorted_tables:
        dump = db.scalar(text(f"SELECT coalesce(string_agg(t::text, ' '), '') FROM {table.name} t"))
        for secret in (phone[3:], "9845012345", "Ananya", "2nd Cross"):
            assert secret not in dump, table.name
    assert world.row(number).total_paise == 50000


def test_a_manager_refunds_only_their_own_shops_orders(world, number, login):
    ask(world, number)
    other = login("manager", world.b)
    seen = lambda c, status="requested": [r["id"] for r in c.get(f"{API}/refunds", params={"status": status}).json()]
    assert (seen(world.manager), seen(other)) == ([1], [])
    assert code(approve(world, who=other)) == "other_shop"
    assert code(other.post(f"{API}/refunds/1/decline", json={"reason": "Not ours"})) == "other_shop"
    assert [approve(world, who=c).status_code for c in (world.rider, world.customer, login("admin"))] == [403, 403, 403]
    assert world.razorpay.calls.count("refund") == 0
    r = approve(world, 30000, who=world.manager).json()
    assert (r["status"], r["decided_by"], world.razorpay.calls.count("refund")) == ("paid", "Manager", 1)
    assert (seen(world.manager, "done"), seen(other, "done")) == ([1], [])
    log = world.db.query(m.AuditLog).filter_by(action="refund_approved").one()
    assert (log.actor_id, log.detail["amount_paise"]) == (world.manager.user.id, 30000)
