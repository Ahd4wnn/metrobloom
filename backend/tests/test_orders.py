import pytest
from conftest import API, code, together

from app import clock
from app import models as m
from app.orders import alert_unconfirmed

BODY = {"confirm": {}, "reject": {"reason": "No stock"}, "pack": {}, "assign": {"rider_id": 1}, "fail": {"reason": "other"}, "complete-override": {"reason": "Lost phone"}, "reschedule": {"slot_id": 1}, "cancel-failed": {}, "refund-request": {"amount_paise": 100, "reason": "Broken"}}


@pytest.mark.parametrize("action", BODY)
def test_manager_cannot_act_on_other_shop(world, login, action):
    r = world.staff(world.order(), action, login("manager", world.b), **BODY[action])
    assert (r.status_code, code(r)) == (403, "other_shop")


@pytest.mark.parametrize("role", ["customer", "rider", "admin"])
@pytest.mark.parametrize("action", [*BODY, "move"])
def test_only_staff_act_on_orders(world, login, role, action):
    who = login(role, world.a if role == "rider" else None)
    assert world.staff(world.order(), action, who, **BODY.get(action, {"shop_id": 1, "slot_id": 1})).status_code == 403


def test_who_sees_contact_details(world, login):
    number = world.order()
    see = lambda c: c.get(f"{API}/staff/orders/{number}").json()
    mine, other, owner, admin = see(world.manager), see(login("manager", world.b)), see(world.owner), see(login("admin"))
    assert mine["phone"] == owner["phone"] == "+919845012345"
    assert (other["status"], other["phone"], other["address"], other["customer_name"]) == ("placed", None, None, "Ananya")
    assert (admin["phone"], admin["address"], admin["customer_name"]) == (None, None, "A***")
    assert world.rider.get(f"{API}/staff/orders/{number}").status_code == 403
    assert all("code" not in v for v in (mine, other, owner, admin))  # only the customer has it


def test_the_whole_way(world):
    number = world.order()
    assert code(world.staff(number, "pack")) == "wrong_status"
    assert world.staff(number, "confirm").json()["status"] == "confirmed"
    assert code(world.staff(number, "confirm")) == "wrong_status"
    assert world.staff(number, "pack").json()["status"] == "packed"
    assert world.staff(number, "assign", rider_id=world.rider.user.id).json()["rider"]["name"] == "Rider"
    assert world.ride(number, "start").json()["status"] == "out_for_delivery"
    seen = world.customer.get(f"{API}/orders/{number}").json()
    assert len(seen["code"]) == 4 and seen["rider_phone"]


def test_rider_must_work_for_the_shop(world, login):
    number = world.order()
    world.staff(number, "confirm"), world.staff(number, "pack")
    for bad in (login("rider", world.b).user, world.manager.user):
        assert code(world.staff(number, "assign", rider_id=bad.id)) == "bad_rider"


def test_reject_gives_back_and_refunds_only_if_paid(world):
    cash, paid = world.order(), world.order(method="razorpay")
    world.pay(paid)
    assert world.stock() == 8
    for n in (cash, paid):
        assert world.staff(n, "reject", reason="Plants were damaged").json()["status"] == "rejected"
    assert (world.stock(), world.booked()) == (10, 0)
    assert (len(world.row(cash).refunds), [r.amount_paise for r in world.row(paid).refunds]) == (0, [50000])


def test_cancel_and_pack_together_one_wins(world):
    number = world.order()
    world.staff(number, "confirm")
    codes = together(lambda: world.customer.post(f"{API}/orders/{number}/cancel").status_code, lambda: world.staff(number, "pack").status_code)
    assert sorted(codes) == [200, 409]
    assert world.stock() == (10 if world.row(number).status == "cancelled" else 9)


def test_cancel_twice_gives_back_once(world):
    number = world.order()
    tap = lambda: world.customer.post(f"{API}/orders/{number}/cancel").status_code
    assert sorted(together(tap, tap)) == [200, 409]
    assert (world.stock(), world.booked()) == (10, 0)


def test_no_cancelling_after_packing(world):
    number = world.order()
    world.staff(number, "confirm"), world.staff(number, "pack")
    assert code(world.customer.post(f"{API}/orders/{number}/cancel")) == "wrong_status"


def test_owner_moves_an_order(world, db):
    number = world.order(qty=2)
    world.staff(number, "confirm")
    assert world.staff(number, "move", shop_id=world.b.id, slot_id=world.slot_b.id).status_code == 403
    r = world.staff(number, "move", world.owner, shop_id=world.b.id, slot_id=world.slot_b.id)
    assert (r.json()["status"], r.json()["shop"]["id"]) == ("placed", world.b.id)
    assert (world.stock(world.a), world.stock(world.b), world.booked(world.slot), world.booked(world.slot_b)) == (10, 8, 0, 1)
    assert code(world.staff(number, "confirm")) == "other_shop"


def test_a_shop_has_as_many_staff_as_it_needs(world):
    first, second = world.order(), world.order()
    other = world.login("manager", world.a)
    assert [world.staff(n, "confirm", who).status_code for n, who in ((first, world.manager), (second, other))] == [200, 200]


def test_the_shop_changes_the_day_and_the_customer_is_told(world, make_slot):
    number, late, full = world.order(), make_slot(world.a, hours_ahead=60), make_slot(world.a, hours_ahead=61, capacity=0)
    assert code(world.staff(number, "day", slot_id=late.id)) == "wrong_status"  # not confirmed yet: that is where the day is picked
    world.staff(number, "confirm")
    told = lambda: world.count(m.Message, template="order_confirmed")
    assert told() == 1
    assert world.staff(number, "day", slot_id=world.slot.id).status_code == 200 and told() == 1  # the same day again
    assert world.staff(number, "day", slot_id=late.id).json()["slot"]["id"] == late.id
    assert (told(), world.booked(), world.booked(late), world.stock()) == (2, 0, 1, 9)
    assert [code(world.staff(number, "day", slot_id=s.id)) for s in (full, world.slot_b)] == ["slot_full", "slot_full"]
    assert (world.booked(late), world.row(number).slot_id) == (1, late.id)


def test_a_day_that_has_passed_cannot_be_confirmed(world, make_slot):
    number = world.order()
    world.later(hours=31)
    world.manager = world.login("manager", world.a)  # staff log in again every 12 hours
    assert code(world.staff(number, "confirm")) == "slot_full"
    assert world.staff(number, "confirm", slot_id=make_slot(world.a, hours_ahead=5).id).status_code == 200


def test_two_shops_staff_swapping_days_never_lock_up(world, make_slot):
    from conftest import together

    other = make_slot(world.a, hours_ahead=40)
    x, y = world.order(), world.order()
    world.staff(x, "confirm")
    world.staff(y, "confirm", slot_id=other.id)
    r = together(lambda: world.staff(x, "day", slot_id=other.id), lambda: world.staff(y, "day", slot_id=world.slot.id))
    assert ([a.status_code for a in r], world.booked(), world.booked(other)) == ([200, 200], 1, 1)


def test_failed_move_changes_nothing(world, db):
    db.get(m.Stock, (world.b.id, world.size.id)).available = 0
    db.commit()
    number = world.order()
    assert code(world.staff(number, "move", world.owner, shop_id=world.b.id, slot_id=world.slot_b.id)) == "out_of_stock"
    assert (world.row(number).shop_id, world.stock(world.a), world.booked(world.slot), world.booked(world.slot_b)) == (world.a.id, 9, 1, 0)


def test_owner_is_told_once_after_two_working_hours(world):
    world.order()
    alert = lambda: (alert_unconfirmed(world.db, clock.now()), world.db.commit())[0]
    world.later(minutes=119)
    assert alert() == 0
    world.later(minutes=1)
    assert [alert(), alert()] == [1, 0]
    assert world.count(m.Message, template="owner_unconfirmed") == 1


def test_night_does_not_count_as_waiting(world, make_slot):
    make_slot(world.a, hours_ahead=40)
    world.later(hours=7)  # 5 pm, an hour before closing
    world.order()
    world.later(hours=16)  # 9 am
    assert alert_unconfirmed(world.db, clock.now()) == 0
    world.later(hours=1)
    assert alert_unconfirmed(world.db, clock.now()) == 1


def test_list_shows_own_shop_first(world, login):
    other = login("customer")
    first = world.order(other, pincode="560002")
    second = world.order()
    r = world.manager.get(f"{API}/staff/orders?status=placed").json()
    assert ([o["number"] for o in r["orders"]], r["counts"]) == ([second, first], {"placed": 2})
    assert [o["number"] for o in world.manager.get(f"{API}/staff/orders?q=1").json()["orders"]] == [first]
    world.staff(second, "reject", reason="Plants were damaged")
    assert [o["number"] for o in world.manager.get(f"{API}/staff/orders?status=done").json()["orders"]] == [second]
