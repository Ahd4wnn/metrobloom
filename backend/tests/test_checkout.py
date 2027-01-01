import pytest
from conftest import API, code, together

from app import models as m
from app.config import settings
from app.flow import rupees


@pytest.mark.parametrize("paise,text", [(0, "₹0"), (99900, "₹999"), (149950, "₹1,499.50"), (12345600, "₹1,23,456"), (1234567800, "₹1,23,45,678")])
def test_rupees(paise, text):
    assert rupees(paise) == text


def test_cash_order_takes_stock_and_slot(world):
    r = world.send(qty=2)
    o = r.json()
    assert (o["status"], o["total_paise"], o["can_cancel"], o["code"]) == ("placed", 100000, True, None)
    assert (world.stock(), world.booked(), world.count(m.Message, template="order_placed")) == (8, 1, 1)


def test_last_plant_sells_once(world, login, db):
    db.get(m.Stock, (world.a.id, world.size.id)).available = 1
    db.commit()
    people = [login("customer"), login("customer")]
    bodies = [world.body(c) for c in people]
    codes = together(*[lambda c=c, b=b: c.post(f"{API}/orders", json=b, headers={"Idempotency-Key": "same-time"}).status_code for c, b in zip(people, bodies, strict=True)])
    assert sorted(codes) == [201, 409]
    assert (world.stock(), world.booked()) == (0, 1)


def test_double_tap_makes_one_order(world):
    body = world.body()
    tap = lambda: world.customer.post(f"{API}/orders", json=body, headers={"Idempotency-Key": "double-tap"}).json()["number"]
    assert len(set(together(tap, tap, tap))) == 1
    assert (tap(), world.stock()) == ("MB-000001", 9)


def test_cod_limit_is_inclusive(world, make_size):
    for price, result in ((200000, 201), (200001, 409)):
        r = world.send(size=make_size(price, {world.a: 5}))
        assert r.status_code == result
    assert code(r) == "cod_not_allowed"


def test_cash_limit_counts_delivery(world, make_size, db):
    db.add(m.Setting(key="delivery_fee_paise", value=4900))
    db.commit()
    assert code(world.send(size=make_size(196000, {world.a: 5}), total=200900)) == "cod_not_allowed"


def test_only_cash_until_razorpay_is_connected(client, world, make_size, monkeypatch):
    monkeypatch.setattr(settings, "razorpay_key_id", "")
    size = make_size(900000, {world.a: 5})
    assert client.get(f"{API}/delivery-info").json()["online"] is False
    q = client.post(f"{API}/quote", json={"items": [{"size_id": size.id, "qty": 1}]}).json()
    assert q["cod_allowed"] is True and q["online"] is False
    assert code(world.send(size=size, method="razorpay")) == "online_not_ready"
    assert world.send(size=size).status_code == 201


def test_free_delivery_amount(world, db):
    db.add_all([m.Setting(key="delivery_fee_paise", value=4900), m.Setting(key="free_delivery_from_paise", value=100000)])
    db.commit()
    quote = lambda qty: world.customer.post(f"{API}/quote", json={"pincode": "560001", "items": [{"size_id": world.size.id, "qty": qty}]}).json()
    assert (quote(1)["delivery_paise"], quote(2)["delivery_paise"]) == (4900, 0)


def test_new_price_is_shown_before_paying(world, db):
    body = world.body()
    db.get(m.PlantSize, world.size.id).price_paise = 60000
    db.commit()
    r = world.customer.post(f"{API}/orders", json=body, headers={"Idempotency-Key": "price-test"})
    assert code(r) == "price_changed" and r.json()["detail"]["quote"]["total_paise"] == 60000
    assert (world.count(m.Order), world.stock()) == (0, 10)


def test_the_shop_picks_the_day_so_a_new_order_only_holds_a_place(world, make_slot):
    sooner, later = make_slot(world.a, capacity=1, hours_ahead=26), make_slot(world.a, hours_ahead=50)
    first, second = world.order(), world.order()
    assert [world.row(n).slot_id for n in (first, second)] == [sooner.id, world.slot.id]
    seen = world.customer.get(f"{API}/orders/{first}").json()
    assert (seen["slot"], "24 to 72 hours" in world.db.query(m.Message).first().params) == (None, False)
    assert world.staff(first, "confirm", slot_id=later.id).json()["slot"]["id"] == later.id
    assert world.customer.get(f"{API}/orders/{first}").json()["slot"]["id"] == later.id
    assert (world.booked(sooner), world.booked(later)) == (0, 1)


def test_no_order_when_every_delivery_is_taken(world, make_slot):
    ask = lambda: world.customer.post(f"{API}/quote", json={"pincode": "560001", "items": [{"size_id": world.size.id, "qty": 1}]}).json()["full"]
    assert ask() is False
    world.db.get(m.Slot, world.slot.id).capacity = 0
    world.db.commit()
    for hours in (20, 70):  # too soon, and ending after 72 hours
        make_slot(world.a, hours_ahead=hours)
    assert (ask(), code(world.send())) == (True, "slot_full")
    assert (world.stock(), world.count(m.Order)) == (10, 0)


def test_address_outside_the_area(world):
    assert code(world.send(pincode="682001")) == "not_served"


def test_hidden_plant_cannot_be_bought(world, db):
    db.get(m.Plant, world.size.plant_id).active = False
    db.commit()
    r = world.send()
    assert code(r) == "out_of_stock" and r.json()["detail"]["size_ids"] == [world.size.id]


def test_strangers_see_nothing(world, login):
    number, other = world.order(), login("customer")
    body = world.body()
    assert other.get(f"{API}/orders/{number}").status_code == 404
    assert other.post(f"{API}/orders/{number}/cancel").status_code == 404
    assert other.post(f"{API}/orders", json=body, headers={"Idempotency-Key": "someone-else"}).status_code == 404
    assert other.delete(f"{API}/addresses/{body['address_id']}").status_code == 404
    assert other.get(f"{API}/orders/nonsense").status_code == 404


def test_bad_baskets(world):
    send = lambda items: world.customer.post(f"{API}/orders", json=world.body() | {"items": items}, headers={"Idempotency-Key": "bad-basket"}).status_code
    size = world.size.id
    assert [send(i) for i in ([], [{"size_id": size, "qty": 0}], [{"size_id": size, "qty": 21}], [{"size_id": size, "qty": -1}], [{"size_id": size, "qty": 1}] * 2)] == [422] * 5


def test_tax_shows_only_with_a_gst_number(world, make_size, db):
    size = make_size(11800, {world.a: 5}, tax_rate_bp=1800)
    plain = world.send(size=size).json()
    assert "gstin" not in plain and "tax_paise" not in plain["items"][0]
    db.add(m.Setting(key="gstin", value="29ABCDE1234F1Z5"))
    db.commit()
    taxed = world.send(size=size).json()
    assert (taxed["gstin"], taxed["items"][0]["tax_paise"], taxed["total_paise"]) == ("29ABCDE1234F1Z5", 1800, 11800)


def test_five_open_orders_at_most(world):
    assert [world.send().status_code for _ in range(6)] == [201] * 5 + [409]


def test_quote_without_a_pincode_still_shows_prices(client, world):
    q = client.post(f"{API}/quote", json={"items": [{"size_id": world.size.id, "qty": 2}, {"size_id": 999, "qty": 1}]}).json()
    assert (q["items_paise"], q["lines"][0]["available"], q["unavailable"]) == (100000, None, [999])
