from datetime import date, time, timedelta

import pytest
from conftest import API

from app import clock
from app import models as m
from app.reports import cell, period


def test_periods():
    day = lambda *d: clock.ist(date(*d))
    assert period("day", date(2026, 12, 31)) == (day(2026, 12, 31), day(2027, 1, 1))
    assert period("week", date(2026, 12, 31)) == (day(2026, 12, 28), day(2027, 1, 4))
    assert period("month", date(2027, 2, 10)) == (day(2027, 2, 1), day(2027, 3, 1))


def test_half_past_midnight_counts_as_that_day(world):
    number = world.out()
    world.clock_at(clock.ist(date(2027, 1, 8), time(0, 30)))
    world.db.query(m.LoginSession).update({"expires_at": clock.now() + timedelta(days=1)})
    world.db.commit()
    assert world.ride(number, "complete", code=world.row(number).delivery_code, cash_paise=50000).status_code == 200
    sales = lambda d: world.owner.get(f"{API}/reports/sales?date={d}").json()["sales_paise"]
    assert (sales("2027-01-07"), sales("2027-01-08")) == (0, 50000)


def test_every_rupee_adds_up(world):
    paid = world.order(method="razorpay")
    world.pay(paid)
    world.delivered(paid)
    cash = [world.delivered(), world.delivered(qty=2)]
    world.staff(world.order(), "reject", reason="No stock")
    failed = world.out()
    world.ride(failed, "fail", reason="not_home")
    world.manager.post(f"{API}/staff/orders/{paid}/refund-request", json={"amount_paise": 20000, "reason": "Broken"})
    world.owner.post(f"{API}/refunds/1/approve", json={"amount_paise": 20000})
    world.manager.post(f"{API}/staff/cash/handover", json={"rider_id": world.rider.user.id, "order_numbers": cash[:1], "received_paise": 45000, "note": "Short"})
    r = world.owner.get(f"{API}/reports/sales").json()
    want = {"orders": 5, "delivered": 3, "sales_paise": 200000, "average_paise": 66666, "razorpay_paise": 50000, "cash_paise": 150000, "refunds_paise": 20000, "fees_paise": 1180, "net_paise": 178820, "cash_waiting_paise": 100000, "cash_difference_paise": -5000, "rejected": 1, "cancelled": 0, "failed": 1}
    assert {k: r[k] for k in want} == want
    assert r["best_sellers"] == [{"name": "Plant 1", "qty": 4, "paise": 200000}]
    assert r["riders"] == [{"id": world.rider.user.id, "name": "Rider", "delivered": 3, "on_time": 3, "failed": 1}]
    assert [s["sales_paise"] for s in r["shops"]] == [200000, 0]
    assert len(r["days"]) == 14 and r["days"][-1]["sales_paise"] == 200000
    assert world.owner.get(f"{API}/reports/sales?shop={world.b.id}").json()["net_paise"] == 0


def test_nothing_sold_is_zero_not_an_error(login):
    r = login("owner").get(f"{API}/reports/sales?kind=month&date=2020-02-29").json()
    assert (r["sales_paise"], r["average_paise"], len(r["days"])) == (0, 0, 29)
    assert login("owner").get(f"{API}/reports/sales?kind=custom&date=2020-02-29&end=2020-01-01").status_code == 422


@pytest.mark.parametrize("bad", ["=1+1", "+1", "-1", "@x"])
def test_formulas_are_made_harmless(bad):
    assert cell(bad) == "'" + bad


def test_spreadsheet(world, make_size):
    world.delivered(size=make_size(50000, {world.a: 5}, name="=1+1"))
    r = world.owner.get(f"{API}/reports/sales.csv")
    row = r.text.splitlines()[1]
    assert "'=1+1, Medium x1" in row and "500.00" in row and "Ananya" not in r.text
    assert "attachment" in r.headers["content-disposition"]


@pytest.mark.parametrize("role", ["manager", "admin", "rider", "customer"])
def test_only_the_owner_sees_money(login, make_shop, role):
    c = login(role, make_shop() if role in ("manager", "rider") else None)
    assert [c.get(f"{API}/reports/{p}").status_code for p in ("sales", "sales.csv")] == [403, 403]
