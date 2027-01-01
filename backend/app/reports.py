import csv
import io
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Response
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session, selectinload

from . import clock
from .db import DB
from .delivery import cash_with_riders
from .errors import ApiError
from .models import AuditLog, CashHandover, Order, OrderItem, Refund, Shop, Slot, User
from .security import Owner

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


def cell(v) -> str:
    """Stops a spreadsheet from running a name that starts like a formula."""
    text = str(v if v is not None else "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/reports/sales.csv")
def sales_csv(user: Owner, db: DB, kind: Kind = "day", date: date | None = None, end: date | None = None, shop: int | None = None):
    """One row per order that was placed, paid, delivered or closed in the period. No customer details."""
    a, b = period(kind, date or clock.today(), end)
    touched = [and_(c >= a, c < b) for c in (Order.placed_at, Order.paid_at, Order.delivered_at, Order.closed_at)]
    q = select(Order).where(touched[0] | touched[1] | touched[2] | touched[3], *([Order.shop_id == shop] if shop else [])).order_by(Order.id)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Order", "Shop", "Status", "Placed", "Delivered", "Plants", "Payment", "Total", "Paid online", "Razorpay fee", "Cash", "Refunded"])
    at = lambda t: t.astimezone(clock.IST).strftime("%Y-%m-%d %H:%M") if t else ""
    rs = lambda p: f"{p / 100:.2f}"
    for o in db.scalars(q.options(selectinload(Order.items), selectinload(Order.shop), selectinload(Order.refunds))):
        plants = "; ".join(f"{i.plant_name}, {i.size_label} x{i.qty}" for i in o.items)
        given = sum(r.amount_paise for r in o.refunds if r.status == "paid")
        w.writerow([o.number, cell(o.shop.name), o.status, at(o.placed_at), at(o.delivered_at), cell(plants), o.payment_method, rs(o.total_paise), rs(o.paid_paise), rs(o.gateway_fee_paise), rs(o.cash_collected_paise), rs(given)])
    name = f"metrobloom-{a.astimezone(clock.IST):%Y-%m-%d}-{kind}.csv"
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})
