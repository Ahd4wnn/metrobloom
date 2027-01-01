from datetime import datetime, timedelta

import pytest
from conftest import code

from app import clock
from app import models as m
from app.shops import available_slots, generate_slots, working_minutes_between

API = "/api/v1"
HOURS = {str(d): ["09:00", "18:00"] for d in range(6)}
SHOP = {"name": "Indiranagar", "address": "12 100 Feet Road", "city": "Bangalore", "hours": HOURS}


def test_only_free_slots_24_to_72_hours_ahead(db, make_shop, make_slot, clock_at):
    clock_at(clock.now())
    shop = make_shop()
    for h in (23, 69):  # the second one ends at 73 hours
        make_slot(shop, hours_ahead=h)
    good, full = make_slot(shop, hours_ahead=30), make_slot(shop, hours_ahead=40, capacity=1)
    full.booked = 1
    db.commit()
    assert [s.id for s in available_slots(db, shop.id, clock.now())] == [good.id]


def test_generate_slots_is_safe_to_repeat(db, make_shop):
    shop = make_shop()
    db.add_all(m.SlotTemplate(shop_id=shop.id, weekday=d, starts=datetime(2027, 1, 1, 9).time(), ends=datetime(2027, 1, 1, 13).time(), capacity=5) for d in range(7))
    db.flush()
    now = clock.ist(datetime(2027, 1, 1).date(), datetime(2027, 1, 1, 10).time())
    assert generate_slots(db, now) == 3  # today's has started
    assert generate_slots(db, now) == 0


def test_new_slot_plan_keeps_booked_orders(db, login, make_shop, clock_at):
    clock_at(clock.ist(datetime(2027, 1, 1).date()))
    owner, shop = login("owner"), make_shop()
    plan = lambda starts, ends, cap: {"slots": [{"weekday": d, "starts": starts, "ends": ends, "capacity": cap} for d in range(7)]}
    url = f"{API}/shops/{shop.id}/slot-templates"
    assert owner.put(url, json=plan("09:00", "13:00", 5)).status_code == 200
    first = db.query(m.Slot).order_by(m.Slot.starts_at).first()
    first.booked = 2
    db.commit()
    assert owner.put(url, json=plan("14:00", "18:00", 3)).status_code == 200
    db.expire_all()
    assert (first.booked, first.capacity) == (2, 2)
    assert {s.capacity for s in db.query(m.Slot).filter(m.Slot.booked == 0)} == {0, 3}
    assert owner.put(url, json={"slots": plan("14:00", "18:00", 3)["slots"][:1] + [{"weekday": 0, "starts": "15:00", "ends": "16:00", "capacity": 1}]}).status_code == 422


def test_pincode_belongs_to_one_shop(client, login, make_shop):
    owner, a, b = login("owner"), make_shop(["560001", "560002"]), make_shop([])
    r = owner.put(f"{API}/shops/{b.id}/pincodes", json={"codes": ["560002", "560003"]})
    assert (r.status_code, code(r)) == (409, "pincode_taken")
    assert owner.put(f"{API}/shops/{a.id}/pincodes", json={"codes": ["560001"]}).status_code == 200
    assert owner.put(f"{API}/shops/{b.id}/pincodes", json={"codes": ["560002", "560003"]}).status_code == 200
    assert client.get(f"{API}/pincodes/560002").json() == {"served": True, "shop_id": b.id, "city": "Bangalore"}
    assert client.get(f"{API}/pincodes/682001").json()["served"] is False
    assert client.get(f"{API}/pincodes/12").status_code == 422


def test_closed_shop_serves_nobody(client, login, make_shop):
    shop = make_shop()
    assert login("owner").put(f"{API}/shops/{shop.id}", json=SHOP | {"active": False}).status_code == 200
    assert client.get(f"{API}/pincodes/560001").json()["served"] is False


@pytest.mark.parametrize("role", ["manager", "rider", "customer", "admin", None])
def test_only_the_owner_runs_the_business(client, login, make_shop, role):
    shop = make_shop()
    c = login(role, shop if role in ("manager", "rider") else None) if role else client
    calls = [("post", "/shops", SHOP), ("put", f"/shops/{shop.id}", SHOP), ("put", f"/shops/{shop.id}/pincodes", {"codes": []}), ("put", f"/shops/{shop.id}/slot-templates", {"slots": []}), ("get", f"/shops/{shop.id}/slot-templates", None),
             ("get", "/staff", None), ("post", "/staff", {"phone": "9845099999", "name": "X", "role": "manager", "shop_id": shop.id}), ("patch", "/staff/1", {"name": "X", "shop_id": shop.id, "active": True}),
             ("put", "/settings", {"cod_limit_paise": 1, "delivery_fee_paise": 1, "free_delivery_from_paise": None, "gstin": None})]
    for verb, path, body in calls:
        assert c.request(verb, API + path, json=body).status_code == (403 if role else 401), path


def test_removing_staff_logs_them_out(login, make_shop):
    owner, shop = login("owner"), make_shop()
    manager = login("manager", shop)
    assert manager.get(f"{API}/me").status_code == 200
    r = owner.patch(f"{API}/staff/{manager.user.id}", json={"name": "Meera", "shop_id": shop.id, "active": False})
    assert r.json()["active"] is False
    assert manager.get(f"{API}/me").status_code == 401


def test_staff_can_only_be_manager_or_rider(login, make_shop):
    owner, shop = login("owner"), make_shop()
    body = {"phone": "9845099999", "name": "Ravi", "shop_id": shop.id}
    assert owner.post(f"{API}/staff", json=body | {"role": "admin"}).status_code == 422
    assert owner.post(f"{API}/staff", json=body | {"role": "rider"}).status_code == 201
    assert code(owner.post(f"{API}/staff", json=body | {"role": "manager"})) == "phone_taken"


def test_settings_are_checked_and_logged(login, db):
    owner, good = login("owner"), {"cod_limit_paise": 300000, "delivery_fee_paise": 4900, "free_delivery_from_paise": 99900, "gstin": "29abcde1234f1z5"}
    assert owner.get(f"{API}/settings").json()["cod_limit_paise"] == 200000
    assert owner.put(f"{API}/settings", json=good | {"gstin": "nope"}).status_code == 422
    assert owner.put(f"{API}/settings", json=good | {"delivery_fee_paise": -1}).status_code == 422
    assert owner.put(f"{API}/settings", json=good).json()["gstin"] == "29ABCDE1234F1Z5"
    assert db.query(m.AuditLog).filter_by(action="setting_changed").count() == 4


def test_working_minutes_skip_the_night(make_shop):
    day = datetime(2027, 1, 4).date()  # a Monday
    start, end = clock.ist(day, datetime(2027, 1, 1, 17).time()), clock.ist(day + timedelta(days=1), datetime(2027, 1, 1, 10).time())
    shop = make_shop()
    assert working_minutes_between(shop, start, end) == 120
    shop.hours = {"0": ["09:00", "18:00"]}
    assert working_minutes_between(shop, start, end) == 60
