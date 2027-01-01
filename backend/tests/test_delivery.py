import pytest
from conftest import API, code, together

from app import models as m


def wrong(world, number):
    return "0000" if world.row(number).delivery_code != "0000" else "1111"


def test_other_riders_order_is_not_found(world, login):
    number, other = world.out(), login("rider", world.a)
    for action, body in (("start", {}), ("complete", {"code": "1"}), ("fail", {"reason": "other"})):
        assert world.ride(number, action, other, **body).status_code == 404
    assert other.get(f"{API}/delivery/orders").json()["orders"] == []


def test_five_wrong_codes_lock_it_until_the_manager_helps(world):
    number = world.out()
    good, bad = world.row(number).delivery_code, wrong(world, number)
    assert code(world.staff(number, "complete-override", reason="Lost phone", cash_paise=50000)) == "code_not_tried"
    assert [code(world.ride(number, "complete", code=bad, cash_paise=50000)) for _ in range(5)] == ["wrong_code"] * 5
    assert world.row(number).status == "out_for_delivery"
    assert code(world.ride(number, "complete", code=good, cash_paise=50000)) == "code_locked"
    r = world.staff(number, "complete-override", reason="Lost phone, checked by calling", cash_paise=50000)
    assert r.json()["status"] == "delivered" and world.count(m.AuditLog, action="order_delivered") == 1


def test_cash_must_be_exact(world):
    number = world.out()
    done = lambda paise: world.ride(number, "complete", code=world.row(number).delivery_code, cash_paise=paise)
    assert [code(done(p)) for p in (49900, 50100, 0)] == ["wrong_cash"] * 3
    assert done(50000).json()["status"] == "delivered"
    assert world.row(number).cash_collected_paise == 50000


def test_no_cash_for_a_paid_order(world):
    number = world.order(method="razorpay")
    world.pay(number)
    world.out(number)
    c = world.row(number).delivery_code
    assert code(world.ride(number, "complete", code=c, cash_paise=100)) == "wrong_cash"
    assert world.ride(number, "complete", code=c).status_code == 200


def test_rider_sees_the_address_only_while_carrying(world):
    number = world.out()
    see = lambda: world.rider.get(f"{API}/delivery/orders/{number}").json()
    assert see()["phone"] == "+919845012345" and see()["to_collect_paise"] == 50000 and "code" not in see()
    world.delivered_now = world.ride(number, "complete", code=world.row(number).delivery_code, cash_paise=50000)
    assert see()["phone"] is None and see()["address"] is None


def test_two_refusals_block_cash_until_the_owner_lifts_it(world):
    for _ in range(2):
        number = world.out()
        assert world.ride(number, "fail", reason="refused").json()["status"] == "delivery_failed"
        world.staff(number, "cancel-failed", restock={})
    r = world.send()
    assert code(r) == "cod_not_allowed" and r.json()["detail"]["reason"] == "online_only"
    assert [c["refusals"] for c in world.owner.get(f"{API}/customers/blocked").json()] == [2]
    assert world.manager.post(f"{API}/customers/{world.customer.user.id}/allow-cash").status_code == 403
    assert world.owner.post(f"{API}/customers/{world.customer.user.id}/allow-cash").status_code == 200
    assert world.send().status_code == 201


def test_not_home_is_not_a_refusal(world):
    world.ride(world.out(), "fail", reason="not_home")
    world.db.expire_all()
    assert world.db.get(m.User, world.customer.user.id).cod_refusals == 0


def test_restock_returns_only_what_is_good(world):
    number = world.out(qty=3)
    world.ride(number, "fail", reason="refused")
    item = world.row(number).items[0].id
    assert world.stock() == 7
    assert code(world.staff(number, "cancel-failed", restock={item: 4})) == "bad_count"
    assert world.staff(number, "cancel-failed", restock={item: 2}).json()["status"] == "cancelled"
    assert world.stock() == 9
    assert code(world.staff(number, "cancel-failed", restock={item: 2})) == "wrong_status"


def test_try_again_replaces_dead_plants(world, make_slot):
    number = world.out(qty=2)
    old = world.row(number).delivery_code
    world.ride(number, "fail", reason="plant_damaged")
    slot = make_slot(world.a, hours_ahead=50)
    r = world.staff(number, "reschedule", slot_id=slot.id, write_off={world.row(number).items[0].id: 1})
    assert (r.json()["status"], r.json()["rider"], world.stock(), world.booked(slot)) == ("packed", None, 7, 1)
    world.staff(number, "assign", rider_id=world.rider.user.id)
    assert world.ride(number, "start").status_code == 200 and len(old) == 4


def test_failed_paid_order_cancelled_is_refunded(world):
    number = world.order(method="razorpay")
    world.pay(number)
    world.out(number)
    world.ride(number, "fail", reason="wrong_address")
    world.staff(number, "cancel-failed")
    assert [r.amount_paise for r in world.row(number).refunds] == [50000]


def give(world, orders, paise, who=None, **k):
    return (who or world.manager).post(f"{API}/staff/cash/handover", json={"rider_id": world.rider.user.id, "order_numbers": orders, "received_paise": paise} | k)


def test_short_handover(world, login):
    orders = [world.delivered(), world.delivered()]
    assert world.manager.get(f"{API}/staff/cash").json()["with_riders"][0]["paise"] == 100000
    assert login("manager", world.b).get(f"{API}/staff/cash").json()["with_riders"] == []
    assert code(give(world, orders, 90000)) == "needs_note"
    assert code(give(world, orders, 90000, login("manager", world.b), note="x")) == "other_shop"
    assert give(world, orders, 90000, note="One note was missing").json()["difference_paise"] == -10000
    after = world.manager.get(f"{API}/staff/cash").json()
    assert after["with_riders"] == [] and after["handovers"][0]["difference_paise"] == -10000


def test_same_cash_cannot_be_handed_over_twice(world):
    number = world.delivered()
    tap = lambda: give(world, [number], 50000).status_code
    assert sorted(together(tap, tap)) == [201, 409]


def test_cash_collected_while_counting_stays_with_the_rider(world):
    first = world.delivered()
    second = world.delivered()
    assert give(world, [first], 50000).status_code == 201
    assert world.manager.get(f"{API}/staff/cash").json()["with_riders"][0]["orders"][0]["number"] == second


@pytest.mark.parametrize("role", ["customer", "admin", "rider"])
def test_cash_pages_are_for_staff(world, login, role):
    c = login(role, world.a if role == "rider" else None)
    assert c.get(f"{API}/staff/cash").status_code == 403 and give(world, ["MB-000001"], 1, c).status_code == 403
