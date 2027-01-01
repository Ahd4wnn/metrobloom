import io
from datetime import date, time, timedelta

import pytest
from conftest import API
from openpyxl import load_workbook

from app import clock
from app import models as m
from app.reports import before, india, period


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


def book(r):
    assert r.status_code == 200, r.text
    return load_workbook(io.BytesIO(r.content))


def rows(sheet) -> list[dict]:
    names = [c.value for c in sheet[4]]
    return [dict(zip(names, [c.value for c in row], strict=True)) for row in sheet.iter_rows(min_row=5)]


def test_excel_report_agrees_with_the_page(world, make_size):
    odd = make_size(11800, {world.a: 5}, name="=1+1")
    paid = world.order(method="razorpay", qty=2)
    world.pay(paid)
    world.delivered(paid)
    cash = world.delivered(size=odd)
    world.staff(world.order(), "reject", reason="No stock")
    world.ride(world.out(), "fail", reason="not_home")
    world.manager.post(f"{API}/staff/orders/{paid}/refund-request", json={"amount_paise": 20000, "reason": "Broken\x07"})
    world.owner.post(f"{API}/refunds/1/approve", json={"amount_paise": 20000})
    world.manager.post(f"{API}/staff/cash/handover", json={"rider_id": world.rider.user.id, "order_numbers": [cash], "received_paise": world.row(cash).total_paise - 5000, "note": "Short"})
    r = world.owner.get(f"{API}/reports/sales").json()
    for kind in ("day", "month"):
        b = book(world.owner.get(f"{API}/reports/sales.xlsx?kind={kind}"))
        assert b.sheetnames == ["Contents", "Sales", "Money", "Order results", "Days", "Orders", "Order plants", "Order times", "Order payments", "Best plants", "Plants sold", "Shops", "Delivery people", "Refunds", "Cash handed over", "Cash waiting"]
        assert [c.value for c in b["Contents"]["A"][4:]] == b.sheetnames[1:] and b["Contents"]["A8"].hyperlink.location == "'Days'!A1"
        first = lambda name, b=b: {x["Shown"]: x["These dates"] for x in rows(b[name])}
        assert first("Sales") == {"Sales": r["sales_paise"] / 100, "Average order": r["average_paise"] / 100}
        assert first("Money") == {"Paid online": r["razorpay_paise"] / 100, "Paid in cash": r["cash_paise"] / 100, "Refunds": -200, "Razorpay fees": -r["fees_paise"] / 100, "What is left": r["net_paise"] / 100}
        assert first("Order results") == {"Placed": 4, "Delivered": 2, "Not delivered": 1, "Rejected by the shop": 1, "Cancelled": 0}
        total = rows(b["Days"])[-1]
        assert (total["Sales"], total["What is left"], total["Orders placed"]) == (r["sales_paise"] / 100, r["net_paise"] / 100, 4)
    by_order = lambda name: {o["Order"]: o for o in rows(b[name])}
    assert by_order("Order payments")[paid]["Refunded"] == 200 and by_order("Order times")[paid]["On time"] == "Yes" and by_order("Orders")[paid]["Plants"] == 2
    assert by_order("Orders")[cash]["Placed"].hour == 10  # in India
    assert by_order("Order plants")[paid]["Together"] == 1000
    assert "Nobody was home" in [o["Why it failed or stopped"] for o in rows(b["Orders"])]
    plants = {p["Plant"]: p for p in rows(b["Plants sold"])}
    assert plants["=1+1"]["Sales"] == 118 and next(c for row in b["Plants sold"]["A5:A7"] for c in row if c.value == "=1+1").data_type == "s"
    assert rows(b["Shops"])[0]["Not delivered"] == 1 and rows(b["Delivery people"])[0]["Too much or too little handed over"] == -50
    assert rows(b["Refunds"])[0]["Reason"] == "Broken" and rows(b["Cash handed over"])[0]["Difference"] == -50
    text = " ".join(str(c.value) for s in b for row in s.iter_rows() for c in row)
    assert "Ananya" not in text and "9845012345" not in text and "Indiranagar" not in text


def test_excel_for_nothing_sold_and_for_one_shop(world):
    world.delivered()
    for q in ("kind=month&date=2020-02-29", f"shop={world.b.id}", "kind=custom&date=2026-01-06&end=2027-01-06"):
        assert book(world.owner.get(f"{API}/reports/sales.xlsx?{q}"))["Sales"]["B5"].value == (500 if "custom" in q else 0)


def test_the_time_before(world):
    day = lambda *d: clock.ist(date(*d))
    assert before("month", day(2027, 3, 1), day(2027, 4, 1)) == (day(2027, 2, 1), day(2027, 3, 1))
    assert before("week", day(2027, 1, 4), day(2027, 1, 11)) == (day(2026, 12, 28), day(2027, 1, 4))
    assert before("custom", day(2027, 1, 10), day(2027, 1, 13)) == (day(2027, 1, 7), day(2027, 1, 10))


def test_rupees_as_written_in_india():
    assert [india(p) for p in (0, 5, 99999, 100000, 12345600, 1234567890)] == ["0.00", "0.05", "999.99", "1,000.00", "1,23,456.00", "1,23,45,678.90"]


@pytest.mark.parametrize("role", ["manager", "admin", "rider", "customer"])
def test_only_the_owner_sees_money(login, make_shop, role):
    c = login(role, make_shop() if role in ("manager", "rider") else None)
    assert [c.get(f"{API}/reports/{p}").status_code for p in ("sales", "sales.xlsx")] == [403, 403]
