import re
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Font
from openpyxl.worksheet.hyperlink import Hyperlink
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import clock, sheets
from .db import DB
from .delivery import cash_with_riders
from .errors import ApiError
from .models import AuditLog, CashHandover, Order, OrderItem, Refund, Shop, Slot, User
from .security import Owner
from .sheets import Column as C

router = APIRouter()
Kind = Literal["day", "week", "month", "custom"]


def period(kind: Kind, day: date, end: date | None = None) -> tuple[datetime, datetime]:
    """Whole days in India. Weeks start on Monday. The end is the first moment after the period."""
    first, last = day, day
    if kind == "week":
        first = day - timedelta(days=day.weekday())
        last = first + timedelta(days=6)
    elif kind == "month":
        first, last = day.replace(day=1), day.replace(day=monthrange(day.year, day.month)[1])
    elif kind == "custom":
        last = end or day
        if last < first or (last - first).days > 366:
            raise ApiError(422, "bad_dates", "Choose an end date after the start date, at most a year apart.")
    return clock.ist(first), clock.ist(last + timedelta(days=1))


def sales_report(db: Session, a: datetime, b: datetime, shop: int | None) -> dict:
    here = [Order.shop_id == shop] if shop else []
    within = lambda col: and_(col >= a, col < b)
    money = lambda col, *w: int(db.scalar(select(func.coalesce(func.sum(col), 0)).select_from(Order).where(*w, *here)))
    delivered = [within(Order.delivered_at), Order.status == "delivered"]
    count, sales = db.execute(select(func.count(), func.coalesce(func.sum(Order.total_paise), 0)).where(*delivered, *here)).one()
    razorpay, fees = money(Order.paid_paise, within(Order.paid_at)), money(Order.gateway_fee_paise, within(Order.paid_at))
    cash = money(Order.cash_collected_paise, within(Order.delivered_at))
    refunds = int(db.scalar(select(func.coalesce(func.sum(Refund.amount_paise), 0)).join(Order).where(Refund.status == "paid", within(Refund.paid_at), *here)))
    stopped = dict(db.execute(select(Order.status, func.count()).where(Order.status.in_(("rejected", "cancelled")), Order.placed_at.is_not(None), within(Order.closed_at), *here).group_by(Order.status)).all())
    on_time = func.count(case((Order.delivered_at <= Slot.ends_at, 1)))
    # Counted from the log, because an order that failed and later arrived still failed once.
    fails = db.execute(select(AuditLog.detail["rider_id"].as_integer().label("rider"), func.count()).join(Order, Order.id == AuditLog.entity_id).where(AuditLog.action == "order_delivery_failed", within(AuditLog.at), *here).group_by("rider")).all()
    failed_by = dict(fails)
    per_rider = {r: (n, t) for r, n, t in db.execute(select(Order.rider_id, func.count(), on_time).join(Slot, Slot.id == Order.slot_id).where(*delivered, *here).group_by(Order.rider_id)).all()}
    names = dict(db.execute(select(User.id, User.name).where(User.id.in_(per_rider.keys() | failed_by.keys()))).all())
    day = func.date(func.timezone("Asia/Kolkata", Order.delivered_at))
    start = min(a, b - timedelta(days=14))
    by_day = dict(db.execute(select(day, func.sum(Order.total_paise)).where(Order.status == "delivered", Order.delivered_at >= start, Order.delivered_at < b, *here).group_by(day)).all())
    first = start.astimezone(clock.IST).date()
    shops = db.execute(select(Shop.id, Shop.name, func.count(Order.id), func.coalesce(func.sum(Order.total_paise), 0), on_time).outerjoin(Order, and_(Order.shop_id == Shop.id, *delivered)).outerjoin(Slot, Slot.id == Order.slot_id).where(*([Shop.id == shop] if shop else [])).group_by(Shop.id).order_by(Shop.id)).all()
    best = db.execute(select(OrderItem.plant_name, func.sum(OrderItem.qty), func.sum(OrderItem.qty * OrderItem.price_paise)).join(Order).where(*delivered, *here).group_by(OrderItem.plant_name).order_by(func.sum(OrderItem.qty).desc(), OrderItem.plant_name).limit(10)).all()
    short = select(func.coalesce(func.sum(CashHandover.difference_paise), 0)).where(within(CashHandover.at), *([CashHandover.shop_id == shop] if shop else []))
    return {
        "from": a, "to": b,
        "orders": db.scalar(select(func.count()).where(within(Order.placed_at), *here)),
        "delivered": count, "sales_paise": int(sales), "average_paise": int(sales) // count if count else 0,
        "razorpay_paise": razorpay, "cash_paise": cash, "refunds_paise": refunds, "fees_paise": fees, "net_paise": razorpay + cash - refunds - fees,
        "cash_waiting_paise": sum(r["paise"] for r in cash_with_riders(db, shop)), "cash_difference_paise": int(db.scalar(short)),
        "rejected": stopped.get("rejected", 0), "cancelled": stopped.get("cancelled", 0), "failed": sum(failed_by.values()),
        "best_sellers": [{"name": n, "qty": int(q), "paise": int(p)} for n, q, p in best],
        "shops": [{"id": i, "name": n, "delivered": c, "sales_paise": int(p), "on_time": t} for i, n, c, p, t in shops],
        "riders": [{"id": r, "name": names.get(r), "delivered": per_rider.get(r, (0, 0))[0], "on_time": per_rider.get(r, (0, 0))[1], "failed": failed_by.get(r, 0)} for r in sorted(names)],
        "days": [{"day": d, "sales_paise": int(by_day.get(d, 0))} for d in (first + timedelta(days=n) for n in range((b - start).days))],
    }  # fmt: skip


@router.get("/reports/sales")
def sales(user: Owner, db: DB, kind: Kind = "day", date: date | None = None, end: date | None = None, shop: int | None = None):
    return sales_report(db, *period(kind, date or clock.today(), end), shop)


# The same report as an Excel file

STATE = {"awaiting_payment": "Not paid yet", "placed": "To confirm", "confirmed": "To pack", "packed": "To send out", "out_for_delivery": "On the way", "delivery_failed": "Not delivered", "delivered": "Delivered", "cancelled": "Cancelled", "rejected": "Rejected"}
REFUND = {"requested": "Waiting for a decision", "declined": "Declined", "processing": "On its way", "paid": "Paid"}

FAILED = {"not_home": "Nobody was home", "wrong_address": "The address was wrong", "refused": "The customer refused it", "plant_damaged": "A plant was damaged", "other": "Something else", "unpaid": "It was not paid in time"}


def india(paise: int) -> str:
    """1,23,456.00"""
    whole, rest = divmod(paise, 100)
    head, tail = str(whole)[:-3], str(whole)[-3:]
    return f"{re.sub(r'(?<=.)(?=(..)+$)', ',', head)}{',' if head else ''}{tail}.{rest:02}"


def days_text(a: datetime, b: datetime) -> str:
    first, last = a.astimezone(clock.IST).date(), b.astimezone(clock.IST).date() - timedelta(days=1)
    say = lambda d: f"{d.day} {d:%B %Y}"
    return say(first) if first == last else f"{say(first)} to {say(last)}"


def before(kind: Kind, a: datetime, b: datetime) -> tuple[datetime, datetime]:
    """The day, week or month before, or as many days as were chosen."""
    return (a - (b - a), a) if kind == "custom" else period(kind, a.astimezone(clock.IST).date() - timedelta(days=1))


def chart(title: str, names: Reference, values: Reference, wide: float, across: bool = False) -> BarChart:
    """Plain orange bars. The ones that lie down carry their own numbers, so they need no lines."""
    c, grey = BarChart(), GraphicalProperties(ln=LineProperties(solidFill=sheets.RULE))
    c.type, c.legend, c.gapWidth, c.roundedCorners, c.title = "bar" if across else "col", None, 60, False, title
    c.title.overlay = False
    c.add_data(values)
    c.set_categories(names)
    c.series[0].graphicalProperties = GraphicalProperties(solidFill=sheets.ORANGE)
    c.x_axis.delete, c.y_axis.delete = False, across
    c.x_axis.graphicalProperties, c.x_axis.majorTickMark = grey, "none"
    c.y_axis.number_format, c.x_axis.number_format = '"₹"#,##0', "d mmm"
    if across:
        c.x_axis.scaling.orientation, c.y_axis.majorGridlines = "maxMin", None
        c.dataLabels = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False, numFmt='"₹"#,##0')
    else:
        c.y_axis.majorGridlines.spPr, c.y_axis.graphicalProperties = grey, GraphicalProperties(ln=LineProperties(noFill=True))
    c.width, c.height = wide, 8.5
    return c


def report_book(db: Session, kind: Kind, a: datetime, b: datetime, shop: int | None) -> Workbook:
    # ponytail: everything is held in memory, good for some ten thousand orders. Beyond that, use openpyxl's write_only mode.
    r, a2_b2 = sales_report(db, a, b, shop), before(kind, a, b)
    old = sales_report(db, *a2_b2, shop)
    here, inside = [Order.shop_id == shop] if shop else [], lambda t: t is not None and a <= t < b
    within = lambda col: and_(col >= a, col < b)
    share = lambda part, whole: part / whole if whole else None
    people, shop_names = dict(db.execute(select(User.id, User.name)).all()), dict(db.execute(select(Shop.id, Shop.name)).all())
    orders = list(db.scalars(select(Order).where(or_(*(within(c) for c in (Order.placed_at, Order.paid_at, Order.delivered_at, Order.closed_at))), *here).options(selectinload(Order.items), selectinload(Order.slot), selectinload(Order.refunds)).order_by(Order.id)))
    refunds = list(db.scalars(select(Refund).join(Order).where(or_(within(Refund.created_at), within(Refund.paid_at)), *here).options(selectinload(Refund.order)).order_by(Refund.id)))
    handed = list(db.scalars(select(CashHandover).where(within(CashHandover.at), *([CashHandover.shop_id == shop] if shop else [])).order_by(CashHandover.at)))
    arrived = [o for o in orders if o.status == "delivered" and inside(o.delivered_at)]
    dates, where = days_text(a, b), shop_names.get(shop, "All shops")
    line = f"{dates}. {where}. Made on {clock.now().astimezone(clock.IST):%d %B %Y, %I:%M %p}."
    book = Workbook()
    book.remove(book.active)

    # Each thing has its own sheet. The first one lists them, with the one number that matters most.
    contents = []
    rs = lambda paise: f"{'-' if paise < 0 else ''}₹{india(abs(paise))}"

    def add(name: str, title: str, about: str, short: str, columns: list[C], rows: list, total: list | None = None, note: str = ""):
        contents.append([name, about, short])
        return sheets.sheet(book, name, title, line, columns, rows, total, note)

    change = lambda key: share(r[key] - old[key], old[key]) if old[key] > 0 else None
    then = lambda unit: [C("Shown", width=30), C("These dates", unit, 24), C(days_text(*a2_b2), unit, 24), C("Change", "percent", 16)]
    compare = lambda lines: [[name, sign * r[key], sign * old[key], change(key)] for name, key, sign in lines]
    open_end = " These dates are not over yet." if b > clock.now() else ""
    sales = add("Sales", "Sales", "How much was sold, next to the time before, with a picture", rs(r["sales_paise"]), then("rupees"), compare([("Sales", "sales_paise", 1), ("Average order", "average_paise", 1)]), note="Sales are orders that were delivered." + open_end)
    *rows, left = compare([("Paid online", "razorpay_paise", 1), ("Paid in cash", "cash_paise", 1), ("Refunds", "refunds_paise", -1), ("Razorpay fees", "fees_paise", -1), ("What is left", "net_paise", 1)])
    add("Money", "Money in and out", "What came in, what went out and what is left", f"{rs(r['net_paise'])} left", then("rupees"), rows, left, "Money that came in and went out in these dates, also for orders that are still on their way." + open_end)
    add("Order results", "What happened to the orders", "Placed, delivered, not delivered, rejected and cancelled", f"{r['delivered']} delivered", then("number"), compare([("Placed", "orders", 1), ("Delivered", "delivered", 1), ("Not delivered", "failed", 1), ("Rejected by the shop", "rejected", 1), ("Cancelled", "cancelled", 1)]), note=open_end.strip())

    # Days
    by = {}
    for d in range((b - a).days):
        by[(a + timedelta(days=d)).astimezone(clock.IST).date()] = [0] * 8
    count = lambda t, n, v: by[t.astimezone(clock.IST).date()].__setitem__(n, by[t.astimezone(clock.IST).date()][n] + v)
    for o in orders:
        if inside(o.placed_at):
            count(o.placed_at, 0, 1)
        if inside(o.paid_at):
            count(o.paid_at, 3, o.paid_paise)
            count(o.paid_at, 6, -o.gateway_fee_paise)
        if inside(o.delivered_at):
            count(o.delivered_at, 4, o.cash_collected_paise)
            if o.status == "delivered":
                count(o.delivered_at, 1, 1)
                count(o.delivered_at, 2, o.total_paise)
    for x in refunds:
        if x.status == "paid" and inside(x.paid_at):
            count(x.paid_at, 5, -x.amount_paise)
    rows = [[datetime.combine(d, datetime.min.time(), clock.IST), *v[:7], sum(v[3:7])] for d, v in by.items()]
    cols = [C("Day", "day", 20), C("Orders placed", "number", 18), C("Delivered", "number"), C("Sales", "rupees", 18), C("Paid online", "rupees", 18), C("Paid in cash", "rupees", 18), C("Refunds", "rupees", 18), C("Razorpay fees", "rupees", 18), C("What is left", "rupees", 18)]
    days = add("Days", "Day by day", "Orders, sales and money for every single day", f"{len(by)} {'day' if len(by) == 1 else 'days'}", cols, rows, ["All days", *(sum(x[n] for x in rows) for n in range(1, 9))])

    # Orders, in four parts
    lists = {"Orders": [], "Order plants": [], "Order times": [], "Order payments": []}
    for o in orders:
        back = sum(x.amount_paise for x in o.refunds if x.status == "paid")
        slot = [o.slot.starts_at, o.slot.ends_at] if o.confirmed_at else [None, None]
        late = ("Yes" if o.delivered_at <= o.slot.ends_at else "No") if o.status == "delivered" else ""
        pay = "Online" if o.payment_method == "razorpay" else "Cash"
        lists["Orders"].append([o.number, o.placed_at, shop_names[o.shop_id], STATE[o.status], sum(i.qty for i in o.items), o.total_paise, pay, people.get(o.rider_id), FAILED.get(o.reason, o.reason)])
        lists["Order plants"] += [[o.number, shop_names[o.shop_id], i.plant_name, i.size_label, i.qty, i.price_paise, i.qty * i.price_paise] for i in o.items]
        lists["Order times"].append([o.number, shop_names[o.shop_id], o.placed_at, o.confirmed_at, *slot, o.packed_at, o.out_at, o.delivered_at, late])
        lists["Order payments"].append([o.number, shop_names[o.shop_id], pay, o.items_paise, o.delivery_paise, o.total_paise, o.paid_paise, o.cash_collected_paise, o.gateway_fee_paise, back, o.received_paise - o.gateway_fee_paise - back])
    note = "Everything that was placed, paid, delivered or stopped in these dates, so one order can be in two reports. For sums, see Sales and Money."
    first, when = [C("Order", width=18), C("Shop", width=22)], lambda name: C(name, "when", 27)
    short = f"{len(orders)} {'order' if len(orders) == 1 else 'orders'}"
    add("Orders", "Every order", "One row for each order, and where it is now", short, [first[0], when("Placed"), first[1], C("Where it is", width=18), C("Plants", "number", 14), C("Total", "rupees", 18), C("Payment", width=15), C("Delivery person", width=22), C("Why it failed or stopped", width=36)], lists["Orders"], note=note)
    add("Order plants", "Plants in every order", "One row for each plant in each order", short, [*first, C("Plant", width=32), C("Size", width=18), C("Number", "number", 15), C("Price of one", "rupees", 20), C("Together", "rupees", 20)], lists["Order plants"], note=note)
    add("Order times", "Times of every order", "When each order was placed, packed, sent out and delivered", short, [*first, when("Placed"), when("Confirmed"), when("Promised from"), when("Promised until"), when("Packed"), when("Sent out"), when("Delivered"), C("On time", width=14)], lists["Order times"], note=note)
    add("Order payments", "Payments of every order", "What was paid, the fees and refunds of each order", short, [*first, C("Payment", width=15), C("Plants", "rupees", 18), C("Delivery fee", "rupees", 18), C("Total", "rupees", 18), C("Paid online", "rupees", 18), C("Paid in cash", "rupees", 18), C("Razorpay fee", "rupees", 18), C("Refunded", "rupees", 18), C("What is left", "rupees", 18)], lists["Order payments"], note=note)

    # Plants
    plants = {}
    for o in arrived:
        for i in o.items:
            one = plants.setdefault((i.plant_name, i.size_label), [set(), 0, 0])
            one[0].add(o.id)
            one[1:] = one[1] + i.qty, one[2] + i.qty * i.price_paise
    worth, fees = sum(p[2] for p in plants.values()), sum(o.delivery_paise for o in arrived)
    rows = [[n, size, len(ids), q, p, share(p, worth)] for (n, size), (ids, q, p) in sorted(plants.items(), key=lambda kv: (-kv[1][2], kv[0]))]
    fee_line = f"Delivery fees of {rs(fees)} are not in these numbers."
    name = lambda x: f"{x[0]}, {x[1]}"
    best = add("Best plants", "The ten best plants", "The plants that brought in the most, with a picture", name(rows[0]) if rows else "None yet", [C("Plant", width=40), C("Sold", "number", 15), C("Sales", "rupees", 20)], [[name(x), x[3], x[4]] for x in rows[:10]])
    add("Plants sold", "Plants sold", "Every plant and size that was sold", f"{sum(x[3] for x in rows)} sold", [C("Plant", width=32), C("Size", width=16), C("Orders", "number", 12), C("Sold", "number", 12), C("Sales", "rupees", 18), C("Part of all plant sales", "percent", 16)], rows, ["All plants", "", None, sum(x[3] for x in rows), worth, share(worth, worth)], fee_line)

    # Shops and people
    failed = dict(db.execute(select(Order.shop_id, func.count()).join(AuditLog, AuditLog.entity_id == Order.id).where(AuditLog.action == "order_delivery_failed", within(AuditLog.at), *here).group_by(Order.shop_id)).all())
    rows = []
    for s in r["shops"]:
        own = [o for o in orders if o.shop_id == s["id"]]
        stopped = lambda what, own=own: sum(o.status == what and o.placed_at is not None and inside(o.closed_at) for o in own)
        rows.append([s["name"], sum(inside(o.placed_at) for o in own), s["delivered"], s["on_time"], share(s["on_time"], s["delivered"]), failed.get(s["id"], 0), stopped("rejected"), stopped("cancelled"), s["sales_paise"], s["sales_paise"] / s["delivered"] if s["delivered"] else None])
    sums = [sum(x[n] for x in rows) for n in range(1, 9) if n != 4]
    add("Shops", "Shops", "Each shop's orders, sales and how often it was on time", f"{len(rows)} {'shop' if len(rows) == 1 else 'shops'}", [C("Shop", width=26), C("Orders placed", "number", 18), C("Delivered", "number"), C("On time", "number"), C("Part on time", "percent"), C("Not delivered", "number"), C("Rejected", "number"), C("Cancelled", "number"), C("Sales", "rupees", 18), C("Average order", "rupees", 18)], rows, ["All shops", *sums[:3], share(sums[2], sums[1]), *sums[3:], r["average_paise"]])
    took = {}
    for o in orders:
        if inside(o.delivered_at):
            took[o.rider_id] = took.get(o.rider_id, 0) + o.cash_collected_paise
    rows = [[p["name"], p["delivered"], p["on_time"], share(p["on_time"], p["delivered"]), p["failed"], took.get(p["id"], 0), sum(h.difference_paise for h in handed if h.rider_id == p["id"])] for p in r["riders"]]
    sums = [sum(x[n] for x in rows) for n in (1, 2, 4, 5, 6)]
    add("Delivery people", "Delivery people", "Each person's deliveries and cash", f"{len(rows)} {'person' if len(rows) == 1 else 'people'}", [C("Name", width=26), C("Delivered", "number"), C("On time", "number"), C("Part on time", "percent"), C("Not delivered", "number"), C("Cash collected", "rupees", 18), C("Too much or too little handed over", "rupees", 24)], rows, ["Everyone", *sums[:2], share(sums[1], sums[0]), *sums[2:]])

    # Refunds and cash
    rows = [[x.order.number, shop_names[x.order.shop_id], x.created_at, x.reason, x.amount_paise, REFUND[x.status], people.get(x.decided_by), x.decided_at, x.decision_reason, x.paid_at, x.reference or x.razorpay_refund_id] for x in refunds]
    add("Refunds", "Refunds", "Every refund, why, and who decided it", f"{rs(r['refunds_paise'])} paid back", [C("Order", width=15), C("Shop", width=18), C("Asked on", "when", 27), C("Reason", width=36), C("Amount", "rupees", 17), C("Where it is", width=22), C("Decided by", width=18), C("Decided on", "when", 27), C("Note", width=30), C("Paid on", "when", 27), C("Payment reference", width=26)], rows, note="Everything that was asked for or paid in these dates.")
    rows = [[h.at, people.get(h.rider_id), shop_names[h.shop_id], people.get(h.manager_id), h.expected_paise, h.received_paise, h.difference_paise, h.note] for h in handed]
    add("Cash handed over", "Cash handed over to the shops", "Cash that delivery people gave to the shops", rs(sum(h.received_paise for h in handed)), [C("When", "when", 27), C("Delivery person", width=20), C("Shop", width=20), C("Taken by", width=20), C("Should be", "rupees", 16), C("Was", "rupees", 16), C("Difference", "rupees", 16), C("Note", width=40)], rows, ["Everything", "", "", "", *(sum(x[n] for x in rows) for n in (4, 5, 6)), ""])

    rows = [[w["rider"], w["shop"], len(w["orders"]), min(x["delivered_at"] for x in w["orders"]), w["paise"]] for w in cash_with_riders(db, shop)]
    add("Cash waiting", "Cash still with delivery people", "Cash that must still be handed over, as of now", rs(r["cash_waiting_paise"]), [C("Delivery person", width=28), C("Shop", width=22), C("Orders", "number", 15), C("Oldest from", "when", 27), C("Amount", "rupees", 20)], rows, ["Everyone", "", sum(x[2] for x in rows), None, r["cash_waiting_paise"]], "This is how it stands now, not in these dates.")

    # The pictures stand under their numbers
    if r["sales_paise"]:
        if len(by) > 1:
            span = {"min_row": 5, "max_row": 4 + len(by)}
            sales.add_chart(chart("Sales by day", Reference(days, min_col=1, **span), Reference(days, min_col=4, **span), 17.9), "A9")
        span = {"min_row": 5, "max_row": 4 + min(len(plants), 10)}
        best.add_chart(chart("Sales", Reference(best, min_col=1, **span), Reference(best, min_col=3, **span), 14.3, across=True), "A17")
        best.page_setup.fitToHeight = 1
    ws = sheets.sheet(book, "Contents", "MetroBloom report", line, [C("Sheet", width=26), C("What it shows", width=64), C("In short", width=32)], contents, note="Press a name to go to that sheet.")
    ws.auto_filter.ref = None
    for cell, (name, *_) in zip(ws["A"][4:], contents, strict=True):
        cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{name}'!A1")
        cell.font = Font("Arial", 10, bold=True, color=sheets.INK, underline="single")
    book.move_sheet(ws, -len(contents))
    book.active = 0
    return book


@router.get("/reports/sales.xlsx")
def sales_excel(user: Owner, db: DB, kind: Kind = "day", date: date | None = None, end: date | None = None, shop: int | None = None):
    """Everything behind the numbers on the page. No customer's name, phone number or address."""
    a, b = period(kind, date or clock.today(), end)
    return sheets.answer(report_book(db, kind, a, b, shop), f"metrobloom-{a.astimezone(clock.IST):%Y-%m-%d}-{kind}")
