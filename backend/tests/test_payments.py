import httpx
import pytest
from conftest import API, code, together

from app import clock, payments
from app import models as m


@pytest.fixture
def number(world):
    return world.order(method="razorpay")


def expire(world, **k):
    world.later(**k or {"minutes": 16})
    n = payments.expire_unpaid(world.db, clock.now())
    world.db.commit()
    return n


def test_order_waits_for_payment(world, number):
    o = world.customer.get(f"{API}/orders/{number}").json()
    assert o["status"] == "awaiting_payment" and o["pay"]["order_id"] == "order_1"
    assert world.manager.get(f"{API}/staff/orders/{number}").status_code == 404
    assert world.pay(number).json()["status"] == "placed"
    row = world.row(number)
    assert (row.paid_paise, row.gateway_fee_paise) == (50000, 1180)


def test_bad_signatures_change_nothing(world, number):
    p = world.razorpay.pay("order_1")
    assert world.verify("order_1", p["id"], "0" * 64).status_code == 400
    assert world.verify("order_1", p["id"], "é").status_code == 400
    assert world.webhook(p, signature="0" * 64).status_code == 400
    assert world.row(number).status == "awaiting_payment"


def test_a_signature_without_money_is_not_paid(world, number):
    assert world.verify("order_1", "pay_fake").json()["status"] == "awaiting_payment"


def test_same_webhook_three_times(world, number):
    p = world.razorpay.pay("order_1")
    assert [world.webhook(p, e).status_code for e in ("evt_1", "evt_1", "evt_2")] == [200] * 3
    assert (world.row(number).status, world.count(m.Message, template="order_placed"), world.count(m.AuditLog, action="payment_received")) == ("placed", 1, 1)


def test_browser_and_webhook_together(world, number):
    p = world.razorpay.pay("order_1")
    assert [r.status_code for r in together(lambda: world.webhook(p), lambda: world.verify("order_1", p["id"]))] == [200, 200]
    assert (world.row(number).status, world.count(m.AuditLog, action="payment_received")) == ("placed", 1)


def test_wrong_amount_is_not_paid(world, number):
    world.webhook(world.razorpay.pay("order_1", amount=100))
    assert (world.row(number).status, world.count(m.AuditLog, action="payment_mismatch")) == ("awaiting_payment", 1)


def test_money_only_held_is_captured(world, number):
    assert world.pay(number, status="authorized").json()["status"] == "placed"
    assert "capture" in world.razorpay.calls


def test_failed_payment_can_be_tried_again(world, number):
    world.razorpay.pay("order_1", status="failed")
    assert world.pay(number).json()["status"] == "placed"


def test_unpaid_order_gives_everything_back(world, number):
    assert (world.stock(), world.booked()) == (9, 1)
    assert expire(world, minutes=14) == 0
    assert expire(world, minutes=2) == 1
    assert (world.row(number).status, world.stock(), world.booked()) == ("cancelled", 10, 0)
    assert world.count(m.Message) == 0


def test_lost_message_never_loses_a_payment(world, number):
    world.razorpay.pay("order_1")
    assert expire(world) == 0
    assert world.row(number).status == "placed"


def test_razorpay_down_means_wait(world, number):
    world.razorpay.down = True
    assert expire(world) == 0
    assert world.row(number).status == "awaiting_payment"
    world.razorpay.down = False
    assert expire(world) == 1


def test_late_payment_carries_on_if_there_is_stock(world, number):
    expire(world)
    world.webhook(world.razorpay.pay("order_1"))
    assert (world.row(number).status, world.stock(), world.booked(), world.count(m.Refund)) == ("placed", 9, 1, 0)


def test_late_payment_without_stock_is_refunded(world, number, db):
    expire(world)
    db.get(m.Stock, (world.a.id, world.size.id)).available = 0
    db.commit()
    p = world.razorpay.pay("order_1")
    world.webhook(p, "evt_1")
    world.webhook(p, "evt_2")
    row = world.row(number)
    assert (row.status, [r.amount_paise for r in row.refunds], world.booked()) == ("cancelled", [50000], 0)


def test_paying_after_cancelling_is_refunded_not_revived(world, number):
    world.customer.post(f"{API}/orders/{number}/cancel")
    world.webhook(world.razorpay.pay("order_1"))
    row = world.row(number)
    assert (row.status, len(row.refunds), world.stock()) == ("cancelled", 1, 10)


def test_razorpay_down_at_checkout_then_retry(world):
    world.razorpay.down = True
    r = world.send(method="razorpay", key="retry-me-1")
    assert (r.status_code, code(r)) == (502, "payment_unavailable")
    world.razorpay.down = False
    r = world.send(method="razorpay", key="retry-me-1")
    assert (r.json()["number"], r.json()["pay"]["order_id"], world.stock()) == ("MB-000001", "order_1", 9)


@pytest.mark.parametrize("status,error", [(500, payments.GatewayDown), (409, payments.GatewayDown), (400, payments.GatewayRefused)])
def test_client_tells_unsure_from_refused(monkeypatch, status, error):
    monkeypatch.setattr(httpx, "request", lambda *a, **k: httpx.Response(status, json={"error": {"description": "no"}}))
    with pytest.raises(error):
        payments.RazorpayClient().refund("pay_1", 1, 1, 100)
