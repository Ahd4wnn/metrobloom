import secrets
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import clock
from .audit import audit
from .db import DB
from .errors import ApiError, not_found
from .fields import words
from .flow import WHOLE, create_refund_request, give_back, lock_order, order_view, reserve, take, transition
from .models import CashHandover, Order, Shop, User
from .orders import done, staff_order
from .security import Owner, Rider, Staff, own_shop

router = APIRouter()
CODE_TRIES, REFUSALS = 5, 2


class Complete(BaseModel):
    code: words(10)
    cash_paise: int = Field(default=0, ge=0)


class Fail(BaseModel):
    reason: Literal["not_home", "wrong_address", "refused", "plant_damaged", "other"]


class Override(BaseModel):
    reason: words(200, 5)
    cash_paise: int = Field(default=0, ge=0)


class Reschedule(BaseModel):
    slot_id: int
    write_off: dict[int, int] = {}  # order item: how many came back dead


class CancelFailed(BaseModel):
    restock: dict[int, int] = {}  # order item: how many can be sold again


def carried(db: Session, number: str, rider: User) -> Order:
    o = lock_order(db, number)
    if o.rider_id != rider.id:
        raise not_found("That order")
    return o


@router.get("/delivery/orders")
def my_deliveries(user: Rider, db: DB):
    q = select(Order).options(*WHOLE).where(Order.rider_id == user.id)
    rows = db.scalars(q.where(Order.status.in_(("out_for_delivery", "packed"))).order_by(Order.status == "packed", Order.id)).all()
    held = db.execute(select(func.coalesce(func.sum(Order.cash_collected_paise), 0), func.count()).where(Order.rider_id == user.id, Order.cash_collected_paise > 0, Order.handover_id.is_(None))).one()
    today = db.scalar(select(func.count()).where(Order.rider_id == user.id, Order.delivered_at >= clock.ist(clock.today())))
    return {"orders": [order_view(o, user) for o in sorted(rows, key=lambda o: (o.status == "packed", o.slot.starts_at))], "cash_paise": held[0], "cash_orders": held[1], "delivered_today": today}


@router.get("/delivery/orders/{number}")
def my_delivery(number: str, user: Rider, db: DB):
    return order_view(carried(db, number, user), user)


@router.post("/delivery/orders/{number}/start")
def start(number: str, user: Rider, db: DB):
    return done(db, transition(db, carried(db, number, user), "out_for_delivery", user), user)


def delivered(db: Session, o: Order, actor: User, cash_paise: int, **detail) -> dict:
    due = o.total_paise if o.payment_method == "cod" else 0
    if cash_paise != due:
        raise ApiError(422, "wrong_cash", "Collect the full amount before you finish." if due else "This order is already paid. Do not take cash.", due_paise=due)
    transition(db, o, "delivered", actor, cash_paise=cash_paise, **detail)
    o.cash_collected_paise = cash_paise
    return done(db, o, actor)


def on_the_way(o: Order) -> None:
    if o.status != "out_for_delivery":
        raise ApiError(409, "wrong_status", "This order is not out for delivery.", status=o.status)


@router.post("/delivery/orders/{number}/complete")
def complete(number: str, body: Complete, user: Rider, db: DB):
    o = carried(db, number, user)
    on_the_way(o)
    if o.code_attempts >= CODE_TRIES:
        raise ApiError(409, "code_locked", "Too many wrong codes. Ask the shop to finish this order.")
    if not secrets.compare_digest(o.delivery_code.encode(), body.code.encode()):
        o.code_attempts += 1
        left = CODE_TRIES - o.code_attempts
        db.commit()
        raise ApiError(422, "wrong_code", f"That code is not right. {left} {'try' if left == 1 else 'tries'} left." if left else "That code is not right. Ask the shop to finish this order.", left=left)
    return delivered(db, o, user, body.cash_paise)


def failed(db: Session, o: Order, actor: User, reason: str) -> dict:
    o.reason = reason
    transition(db, o, "delivery_failed", actor, reason=reason, rider_id=o.rider_id)
    if reason == "refused" and o.payment_method == "cod":
        customer = db.scalars(select(User).where(User.id == o.customer_id).with_for_update().execution_options(populate_existing=True)).one()
        customer.cod_refusals += 1
        customer.online_only = customer.online_only or customer.cod_refusals >= REFUSALS
    return done(db, o, actor)


@router.post("/delivery/orders/{number}/fail")
def fail(number: str, body: Fail, user: Rider, db: DB):
    return failed(db, carried(db, number, user), user, body.reason)


@router.post("/staff/orders/{number}/fail")
def staff_fail(number: str, body: Fail, user: Staff, db: DB):
    """When the delivery person cannot do it themselves, for example after a lost phone."""
    return failed(db, staff_order(db, number, user), user, body.reason)


@router.post("/staff/orders/{number}/complete-override")
def override(number: str, body: Override, user: Staff, db: DB):
    o = staff_order(db, number, user)
    on_the_way(o)
    if o.code_attempts < CODE_TRIES:
        raise ApiError(409, "code_not_tried", "Only after 5 wrong codes.")
    return delivered(db, o, user, body.cash_paise, override=body.reason)


def part_of(o: Order, counts: dict[int, int]) -> list[tuple[int, int]]:
    by_id = {i.id: i for i in o.items}
    if any(k not in by_id or not 0 <= n <= by_id[k].qty for k, n in counts.items()):
        raise ApiError(422, "bad_count", "That is more plants than the order has.")
    totals: dict[int, int] = {}
    for k, n in counts.items():
        totals[by_id[k].size_id] = totals.get(by_id[k].size_id, 0) + n
    return [(s, n) for s, n in totals.items() if n]


def back_at_shop(o: Order) -> None:
    if o.status != "delivery_failed":
        raise ApiError(409, "wrong_status", "This order did not fail.", status=o.status)


@router.post("/staff/orders/{number}/reschedule")
def reschedule(number: str, body: Reschedule, user: Staff, db: DB):
    o = staff_order(db, number, user)
    back_at_shop(o)
    dead = part_of(o, body.write_off)
    reserve(db, o.shop_id, body.slot_id, [], clock.now())
    take(db, o.shop_id, dead)
    o.slot_id, o.rider_id, o.reason, o.code_attempts, o.delivery_code = body.slot_id, None, None, 0, f"{secrets.randbelow(10**4):04d}"
    db.flush()
    db.refresh(o)
    transition(db, o, "packed", user, written_off=dead)
    o.closed_at = None
    return done(db, o, user)


@router.post("/staff/orders/{number}/cancel-failed")
def cancel_failed(number: str, body: CancelFailed, user: Staff, db: DB):
    o = staff_order(db, number, user)
    back_at_shop(o)
    good = part_of(o, body.restock)
    transition(db, o, "cancelled", user, restocked=good)
    give_back(db, o.shop_id, good)
    if o.received_paise:
        create_refund_request(db, o, o.received_paise, "Could not be delivered", user)
    return done(db, o, user)


# Cash from the delivery person to the shop


def cash_with_riders(db: Session, shop_id: int | None) -> list[dict]:
    q = select(Order, User.name, Shop.name).join(User, User.id == Order.rider_id).join(Shop, Shop.id == Order.shop_id).where(Order.cash_collected_paise > 0, Order.handover_id.is_(None))
    out: dict[tuple, dict] = {}
    for o, rider, shop in db.execute(q.where(Order.shop_id == shop_id) if shop_id else q).all():
        row = out.setdefault((o.rider_id, o.shop_id), {"rider_id": o.rider_id, "rider": rider, "shop_id": o.shop_id, "shop": shop, "paise": 0, "orders": []})
        row["paise"] += o.cash_collected_paise
        row["orders"].append({"number": o.number, "paise": o.cash_collected_paise, "delivered_at": o.delivered_at})
    return sorted(out.values(), key=lambda r: -r["paise"])


class Handover(BaseModel):
    rider_id: int
    order_numbers: list[str] = Field(min_length=1, max_length=500)
    received_paise: int = Field(ge=0, le=100_000_000)
    note: words(200, 0) = ""


@router.get("/staff/cash")
def cash(user: Staff, db: DB):
    shop_id = None if user.role == "owner" else user.shop_id
    q = select(CashHandover, User.name, Shop.name).join(User, User.id == CashHandover.rider_id).join(Shop, Shop.id == CashHandover.shop_id).order_by(CashHandover.id.desc()).limit(30)
    keep = ("id", "expected_paise", "received_paise", "difference_paise", "note", "at")
    rows = db.execute(q.where(CashHandover.shop_id == shop_id) if shop_id else q).all()
    return {"with_riders": cash_with_riders(db, shop_id), "handovers": [{k: getattr(h, k) for k in keep} | {"rider": rider, "shop": shop} for h, rider, shop in rows]}


@router.post("/staff/cash/handover", status_code=201)
def handover(body: Handover, user: Staff, db: DB):
    """Names its orders, so cash collected while the manager is counting is never swept in."""
    orders = [lock_order(db, n) for n in sorted(set(body.order_numbers), key=lambda n: (len(n), n))]
    shops = {o.shop_id for o in orders}
    if len(shops) != 1:
        raise ApiError(422, "mixed_shops", "Record one shop at a time.")
    own_shop(user, shop_id := shops.pop())
    if any(o.rider_id != body.rider_id or not o.cash_collected_paise or o.handover_id for o in orders):
        raise ApiError(409, "already_handed_over", "This list has changed. Please open the page again.")
    expected = sum(o.cash_collected_paise for o in orders)
    diff = body.received_paise - expected
    if diff and not body.note:
        raise ApiError(422, "needs_note", "Write down why the amount is different.")
    h = CashHandover(rider_id=body.rider_id, shop_id=shop_id, manager_id=user.id, expected_paise=expected, received_paise=body.received_paise, difference_paise=diff, note=body.note, at=clock.now())
    db.add(h)
    db.flush()
    for o in orders:
        o.handover_id = h.id
    audit(db, user, "cash_handed_over", "cash_handover", h.id, {"expected_paise": expected, "received_paise": body.received_paise, "orders": len(orders)})
    return {"id": h.id, "expected_paise": expected, "difference_paise": diff}


# Customers who refused cash orders


@router.get("/customers/blocked")
def blocked(user: Owner, db: DB):
    return [{"id": u.id, "name": u.name, "phone": u.phone, "refusals": u.cod_refusals} for u in db.scalars(select(User).where(User.online_only, User.deleted_at.is_(None)).order_by(User.id.desc()))]


@router.post("/customers/{user_id}/allow-cash")
def allow_cash(user_id: int, user: Owner, db: DB):
    u = db.scalar(select(User).where(User.id == user_id, User.role == "customer").with_for_update())
    if not u:
        raise not_found("That customer")
    u.online_only, u.cod_refusals = False, 0
    audit(db, user, "cash_allowed", "user", u.id)
    return {"ok": True}
