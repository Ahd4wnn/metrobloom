"""The rules every order follows. Lock order everywhere: order, then slot, then stock by size."""

import re
from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from . import clock
from .audit import audit
from .config import settings
from .errors import ApiError, not_found
from .messages import enqueue
from .models import Order, OrderItem, PlantSize, Refund, Slot, Stock, User
from .shops import available_slots, slot_view

ALLOWED: dict[str, set[str]] = {
    "awaiting_payment": {"placed", "cancelled"},
    "placed": {"confirmed", "rejected", "cancelled", "placed"},
    "confirmed": {"packed", "rejected", "cancelled", "placed"},
    "packed": {"out_for_delivery", "rejected"},
    "out_for_delivery": {"delivered", "delivery_failed"},
    "delivery_failed": {"packed", "cancelled"},
    "delivered": set(),
    "rejected": set(),
    "cancelled": set(),
}
STAMP = {"placed": "placed_at", "confirmed": "confirmed_at", "packed": "packed_at", "out_for_delivery": "out_at", "delivered": "delivered_at", "delivery_failed": "closed_at", "rejected": "closed_at", "cancelled": "closed_at"}
TELL = {"placed": "order_placed", "confirmed": "order_confirmed", "out_for_delivery": "out_for_delivery", "delivered": "order_delivered", "delivery_failed": "delivery_failed", "rejected": "order_cancelled", "cancelled": "order_cancelled"}
SAY = {"awaiting_payment": "waiting for payment", "delivery_failed": "marked as not delivered", "out_for_delivery": "out for delivery"}
REFUND_WINDOW = timedelta(hours=24)


def rupees(paise: int) -> str:
    whole, part = divmod(paise, 100)
    head, tail = str(whole)[:-3], str(whole)[-3:]
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return "₹" + (f"{head},{tail}" if head else tail) + (f".{part:02d}" if part else "")


def order_id(number: str) -> int:
    m = re.fullmatch(r"MB-0*([1-9]\d{0,8})", number.upper())
    if not m:
        raise not_found("That order")
    return int(m[1])


def lock_order(db: Session, number: str | int) -> Order:
    key = number if isinstance(number, int) else order_id(number)
    o = db.scalar(select(Order).where(Order.id == key).with_for_update().execution_options(populate_existing=True))
    if not o:
        raise not_found("That order")
    return o


def when(slot: Slot) -> str:
    a, b = slot.starts_at.astimezone(clock.IST), slot.ends_at.astimezone(clock.IST)
    hour = lambda t: t.strftime("%I:%M %p").lstrip("0").replace(":00", "").lower()
    return f"{a:%A} {a.day} {a:%B}, {hour(a)} to {hour(b)}"


def book(db: Session, shop_id: int, slot_id: int, earliest: datetime) -> bool:
    slot = update(Slot).where(Slot.id == slot_id, Slot.shop_id == shop_id, Slot.starts_at >= earliest, Slot.booked < Slot.capacity)
    return bool(db.execute(slot.values(booked=Slot.booked + 1).execution_options(synchronize_session=False)).rowcount)


def book_soonest(db: Session, shop_id: int, now: datetime) -> int:
    """Holds a place for a new order. The shop picks the real day when it confirms."""
    for s in available_slots(db, shop_id, now):
        if book(db, shop_id, s.id, now):
            return s.id
    raise ApiError(409, "slot_full", "Every delivery in the next 3 days is taken. Please try again tomorrow.")


def reserve(db: Session, shop_id: int, slot_id: int, items: Iterable[tuple[int, int]], earliest: datetime) -> None:
    if not book(db, shop_id, slot_id, earliest):
        raise ApiError(409, "slot_full", "That delivery time is no longer open. Please choose another.")
    take(db, shop_id, items)


def lock_slots(db: Session, *ids: int) -> None:
    """In id order, so two orders that swap times cannot block each other."""
    db.scalars(select(Slot.id).where(Slot.id.in_(ids)).order_by(Slot.id).with_for_update()).all()


def set_day(db: Session, o: Order, slot_id: int, actor: User) -> bool:
    """Gives the order another delivery time at the same shop. False if it already has that one."""
    if slot_id == o.slot_id and o.slot.starts_at > clock.now():
        return False
    lock_slots(db, o.slot_id, slot_id)
    reserve(db, o.shop_id, slot_id, [], clock.now())
    release_slot(db, o)
    audit(db, actor, "order_day_set", "order", o.id, {"slot_id": [o.slot_id, slot_id]})
    o.slot_id = slot_id
    db.flush()
    db.refresh(o)
    return True


def take(db: Session, shop_id: int, items: Iterable[tuple[int, int]]) -> None:
    missing = []
    for size_id, qty in sorted(items):
        q = update(Stock).where(Stock.shop_id == shop_id, Stock.size_id == size_id, Stock.available >= qty)
        if not db.execute(q.values(available=Stock.available - qty).execution_options(synchronize_session=False)).rowcount:
            missing.append(size_id)
    if missing:
        raise ApiError(409, "out_of_stock", "Some plants just sold out.", size_ids=missing)


def give_back(db: Session, shop_id: int, items: Iterable[tuple[int, int]]) -> None:
    for size_id, qty in sorted(items):
        q = update(Stock).where(Stock.shop_id == shop_id, Stock.size_id == size_id).values(available=Stock.available + qty)
        db.execute(q.execution_options(synchronize_session=False))


def lines(o: Order) -> list[tuple[int, int]]:
    return [(i.size_id, i.qty) for i in o.items]


def release_slot(db: Session, o: Order) -> None:
    db.execute(update(Slot).where(Slot.id == o.slot_id, Slot.booked > 0).values(booked=Slot.booked - 1).execution_options(synchronize_session=False))


def release(db: Session, o: Order) -> None:
    """Gives the plants and the delivery time back."""
    release_slot(db, o)
    give_back(db, o.shop_id, lines(o))


def transition(db: Session, o: Order, to: str, actor: User | None, **detail) -> Order:
    """The only way an order's status changes. The caller must hold the order's lock."""
    if to not in ALLOWED[o.status]:
        raise ApiError(409, "wrong_status", f"This order is already {SAY.get(o.status, o.status)}.", status=o.status)
    audit(db, actor, f"order_{to}", "order", o.id, {"from": o.status} | detail)
    o.status = to
    setattr(o, STAMP[to], clock.now())
    if to == "placed":
        o.waiting_since, o.escalated_at = clock.now(), None
    if (template := TELL.get(to)) and not (to == "cancelled" and o.reason == "unpaid"):
        tell(db, o, template)
    return o


def tell(db: Session, o: Order, template: str, **extra) -> None:
    params = {
        "number": o.number,
        "when": when(o.slot),
        "rider": (o.rider.name if o.rider else None) or "our delivery person",
        "code": o.delivery_code,
        "link": f"{settings.site_origin}/orders/{o.number}",
        "refund": "We will send your money back." if o.received_paise else "Nothing was charged.",
        "shop": o.shop.name,
    }
    enqueue(db, o.customer.phone, template, params | extra, o.id)


def create_refund_request(db: Session, o: Order, amount_paise: int, reason: str, actor: User | None, photo: str | None = None) -> Refund:
    r = Refund(order_id=o.id, amount_paise=amount_paise, reason=reason, photo=photo, requested_by=actor.id if actor else None, created_at=clock.now(), status="requested")
    db.add(r)
    db.flush()
    audit(db, actor, "refund_requested", "order", o.id, {"refund_id": r.id, "amount_paise": amount_paise})
    return r


def stop(db: Session, o: Order, to: str, actor: User | None, reason: str) -> Order:
    """Rejects or cancels an order that has not left the shop, and asks for the money back if it was paid."""
    before = o.status
    o.reason = reason
    transition(db, o, to, actor)
    if before != "delivery_failed":
        release(db, o)
    if o.received_paise:
        create_refund_request(db, o, o.received_paise, "Order cancelled", actor)
    return o


# What each person may see


def refund_view(r: Refund) -> dict:
    return {"id": r.id, "amount_paise": r.amount_paise, "reason": r.reason, "status": r.status, "decision_reason": r.decision_reason, "created_at": r.created_at, "paid_at": r.paid_at}


def refund_until(o: Order) -> datetime | None:
    open_or_paid = [r for r in o.refunds if r.status != "declined"]
    until = o.delivered_at + REFUND_WINDOW if o.status == "delivered" and o.delivered_at else None
    return until if until and until > clock.now() and not open_or_paid else None


# Loads everything order_view needs in a few queries, however long the list is.
WHOLE = [selectinload(getattr(Order, k)) for k in ("shop", "slot", "rider", "refunds")] + [selectinload(Order.items).selectinload(OrderItem.size).selectinload(PlantSize.plant)]


def order_view(o: Order, viewer: User) -> dict:
    """The only place that decides who sees a customer's details."""
    mine = o.customer_id == viewer.id
    shop_staff = viewer.role == "owner" or (viewer.role == "manager" and viewer.shop_id == o.shop_id)
    carrying = viewer.role == "rider" and o.rider_id == viewer.id and o.status in ("packed", "out_for_delivery")
    contact = mine or shop_staff or carrying
    name = o.address["name"] or "Deleted customer"
    view = {
        "number": o.number,
        "status": o.status,
        "payment_method": o.payment_method,
        "items_paise": o.items_paise,
        "delivery_paise": o.delivery_paise,
        "total_paise": o.total_paise,
        "paid": bool(o.received_paise),
        "shop": {"id": o.shop_id, "name": o.shop.name},
        "slot": slot_view(o.slot) if o.confirmed_at or not mine else None,  # the shop has not picked the day yet
        "customer_name": f"{name[0]}***" if viewer.role == "admin" else name,
        "phone": o.address["phone"] if contact else None,
        "address": {k: o.address[k] for k in ("line1", "line2", "landmark", "pincode")} if contact else None,
        "rider": {"id": o.rider_id, "name": o.rider.name} if o.rider else None,
        "reason": o.reason,
        "times": {k: getattr(o, k) for k in ("created_at", "placed_at", "confirmed_at", "packed_at", "out_at", "delivered_at", "closed_at")},
        "items": [
            {"id": i.id, "size_id": i.size_id, "name": i.plant_name, "label": i.size_label, "price_paise": i.price_paise, "qty": i.qty, "slug": i.size.plant.slug, "photo": next(iter(i.size.plant.photos), None)}
            | ({"tax_paise": i.price_paise * i.qty * i.tax_rate_bp // (10000 + i.tax_rate_bp), "tax_rate_bp": i.tax_rate_bp} if o.gstin else {})
            for i in o.items
        ],
    }
    if o.gstin:
        view["gstin"] = o.gstin
    if mine or shop_staff:
        view["refunds"] = [refund_view(r) for r in o.refunds]
        view["received_paise"] = o.received_paise
    if mine:
        waiting = o.status == "awaiting_payment"
        view |= {
            "code": o.delivery_code if o.status == "out_for_delivery" else None,
            "rider_phone": o.rider.phone if o.rider and o.status == "out_for_delivery" else None,
            "shop_phone": o.shop.phone,
            "can_cancel": "cancelled" in ALLOWED[o.status] and o.status != "delivery_failed",
            "refund_until": refund_until(o),
            "pay": {"key": settings.razorpay_key_id, "order_id": o.razorpay_order_id, "until": o.expires_at} if waiting and o.razorpay_order_id else None,
        }
    elif shop_staff or carrying:
        view |= {"code_locked": o.code_attempts >= 5, "to_collect_paise": o.total_paise if o.payment_method == "cod" and o.status != "delivered" else 0}
    return view
