from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from . import clock
from .audit import audit
from .db import DB
from .errors import ApiError, not_found
from .fields import words
from .flow import WHOLE, lines, lock_order, lock_slots, order_id, order_view, release, reserve, set_day, stop, tell, transition
from .messages import enqueue
from .models import Order, Shop, User
from .security import Anyone, Owner, Staff, own_shop
from .shops import shop_or_404, working_minutes_between

router = APIRouter(prefix="/staff/orders")
WAIT_MINUTES = 120
DONE = ("delivered", "cancelled", "rejected")


class Reason(BaseModel):
    reason: words(200)


class Assign(BaseModel):
    rider_id: int


class Day(BaseModel):
    slot_id: int


class Confirm(BaseModel):
    slot_id: int | None = None  # nothing: keep the place held when the order was made


class Move(BaseModel):
    shop_id: int
    slot_id: int


def done(db: Session, o: Order, user: User) -> dict:
    db.flush()
    db.refresh(o)
    return order_view(o, user)


def staff_order(db: Session, number: str, user: User) -> Order:
    """Locked, and only if it belongs to this person's shop."""
    o = lock_order(db, number)
    own_shop(user, o.shop_id)
    return o


def viewer(user: User) -> None:
    if user.role not in ("owner", "manager", "admin"):
        raise ApiError(403, "not_allowed", "Your account cannot do this.")


@router.get("")
def list_orders(user: Anyone, db: DB, status: str | None = None, shop: int | None = None, before: int | None = None, q: words(20, 0) = ""):
    viewer(user)
    where = [Order.status != "awaiting_payment"]
    if shop:
        where.append(Order.shop_id == shop)
    counts = dict(db.execute(select(Order.status, func.count()).where(*where).group_by(Order.status)).all())
    if status:
        where.append(Order.status.in_(DONE) if status == "done" else Order.status == status)
    if q:
        where.append(Order.id == order_id(q if q.upper().startswith("MB-") else f"MB-{q}"))
    if before:
        where.append(Order.id < before)
    waiting = status in ("placed", "confirmed", "packed", "out_for_delivery", "delivery_failed")
    # Work still to do: this person's shop first, then the longest wait. History: newest first.
    by = [case((Order.shop_id == (user.shop_id or 0), 0), else_=1), Order.waiting_since, Order.id] if waiting else [Order.id.desc()]
    rows = list(db.scalars(select(Order).where(*where).options(*WHOLE).order_by(*by).limit(200 if waiting else 51)))
    more = not waiting and len(rows) > 50
    rows = rows if waiting else rows[:50]
    return {"orders": [order_view(o, user) for o in rows], "counts": counts, "next": order_id(rows[-1].number) if more else None}


@router.get("/{number}")
def read_order(number: str, user: Anyone, db: DB):
    viewer(user)
    o = db.get(Order, order_id(number))
    if not o or o.status == "awaiting_payment":
        raise not_found("That order")
    return order_view(o, user)


@router.post("/{number}/confirm")
def confirm(number: str, user: Staff, db: DB, body: Confirm | None = None):
    """The shop picks the delivery day here, and the message to the customer names it."""
    o = staff_order(db, number, user)
    if o.status == "placed":
        set_day(db, o, (body and body.slot_id) or o.slot_id, user)
    return done(db, transition(db, o, "confirmed", user), user)


@router.post("/{number}/day")
def change_day(number: str, body: Day, user: Staff, db: DB):
    o = staff_order(db, number, user)
    if o.status not in ("confirmed", "packed"):
        raise ApiError(409, "wrong_status", "The day can only change before the plants leave the shop.", status=o.status)
    if set_day(db, o, body.slot_id, user):
        tell(db, o, "order_confirmed")
    return done(db, o, user)


@router.post("/{number}/reject")
def reject(number: str, body: Reason, user: Staff, db: DB):
    return done(db, stop(db, staff_order(db, number, user), "rejected", user, body.reason), user)


@router.post("/{number}/pack")
def pack(number: str, user: Staff, db: DB):
    o = staff_order(db, number, user)
    if o.status != "confirmed":
        raise ApiError(409, "wrong_status", "Only a confirmed order can be packed.", status=o.status)
    return done(db, transition(db, o, "packed", user), user)


@router.post("/{number}/assign")
def assign(number: str, body: Assign, user: Staff, db: DB):
    o = staff_order(db, number, user)
    if o.status != "packed":
        raise ApiError(409, "wrong_status", "Only a packed order can be given to a delivery person.", status=o.status)
    rider = db.scalar(select(User).where(User.id == body.rider_id, User.role == "rider", User.active, User.shop_id == o.shop_id).with_for_update(read=True))
    if not rider:
        raise ApiError(409, "bad_rider", "That person does not deliver for this shop.")
    audit(db, user, "order_assigned", "order", o.id, {"rider_id": [o.rider_id, rider.id]})
    o.rider_id = rider.id
    return done(db, o, user)


@router.post("/{number}/move")
def move(number: str, body: Move, user: Owner, db: DB):
    """To another shop. The new shop must have the plants and the time free, or nothing changes."""
    o = lock_order(db, number)
    if o.status not in ("placed", "confirmed"):
        raise ApiError(409, "wrong_status", "An order can only move before it is packed.", status=o.status)
    if body.shop_id == o.shop_id:
        raise ApiError(409, "same_shop", "The order is already at that shop.")
    if not shop_or_404(db, body.shop_id).active:
        raise ApiError(409, "shop_closed", "That shop is not open.")
    old, items = o.shop_id, lines(o)
    lock_slots(db, o.slot_id, body.slot_id)
    reserve(db, body.shop_id, body.slot_id, items, clock.now())
    release(db, o)
    o.shop_id, o.slot_id, o.rider_id = body.shop_id, body.slot_id, None
    db.flush()
    db.refresh(o)
    audit(db, user, "order_moved", "order", o.id, {"shop_id": [old, body.shop_id]})
    o.status, o.waiting_since, o.escalated_at, o.confirmed_at = "placed", clock.now(), None, None
    return done(db, o, user)


def alert_unconfirmed(db: Session, now: datetime) -> int:
    sent = 0
    owners = list(db.scalars(select(User).where(User.role == "owner", User.active)))
    q = select(Order).join(Shop).where(Order.status == "placed", Order.escalated_at.is_(None)).with_for_update(of=Order, skip_locked=True)
    for o in db.scalars(q):
        if working_minutes_between(o.shop, o.waiting_since, now) >= WAIT_MINUTES:
            o.escalated_at = now
            for owner in owners:
                enqueue(db, owner.phone, "owner_unconfirmed", {"number": o.number, "shop": o.shop.name}, o.id)
            sent += 1
    return sent
