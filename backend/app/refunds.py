import logging
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from . import clock, payments, photos
from .audit import audit
from .checkout import OPEN, own_order
from .db import DB
from .errors import ApiError, not_found
from .fields import words
from .flow import create_refund_request, lock_order, order_view, refund_until, refund_view, rupees, tell
from .models import Address, Message, Order, OtpChallenge, Refund, User
from .orders import done, staff_order
from .payments import GatewayDown, GatewayRefused
from .security import COOKIE, Customer, Staff, own_shop
from .staff import end_sessions

router = APIRouter()
log = logging.getLogger("metrobloom")


class Ask(BaseModel):
    amount_paise: int = Field(ge=100)
    reason: words(200)


class Approve(BaseModel):
    amount_paise: int = Field(ge=100)
    reference: words(60, 0) = ""


class Decline(BaseModel):
    reason: words(200, 3)


@router.post("/orders/{number}/refund-request", status_code=201)
def customer_asks(number: str, reason: Annotated[words(200), Form()], photo: UploadFile, user: Customer, db: DB):
    own_order(db, number, user)
    o = lock_order(db, number)
    if not refund_until(o):
        asked = any(r.status != "declined" for r in o.refunds)
        raise ApiError(409, "refund_closed", "You already asked for a refund on this order." if asked else "Refunds can be asked for within 24 hours of delivery.")
    create_refund_request(db, o, o.received_paise, reason, user, photos.save_photo(photo, private=True))
    return done(db, o, user)


@router.post("/staff/orders/{number}/refund-request", status_code=201)
def staff_asks(number: str, body: Ask, user: Staff, db: DB):
    o = staff_order(db, number, user)
    if body.amount_paise > left_to_refund(db, o):
        raise ApiError(409, "too_much", f"Only {rupees(left_to_refund(db, o))} can still be refunded.")
    create_refund_request(db, o, body.amount_paise, body.reason, user)
    return done(db, o, user)


def left_to_refund(db: Session, o: Order) -> int:
    given = db.scalar(select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(Refund.order_id == o.id, Refund.status.in_(("processing", "paid"))))
    return o.received_paise - given


def desk_view(r: Refund, db: Session, user: User) -> dict:
    return refund_view(r) | {"has_photo": bool(r.photo), "reference": r.reference, "decided_by": db.scalar(select(User.name).where(User.id == r.decided_by)) if r.decided_by else None, "left_paise": left_to_refund(db, r.order), "asked_by_customer": r.requested_by == r.order.customer_id, "order": order_view(r.order, user)}


@router.get("/refunds")
def list_refunds(user: Staff, db: DB, status: str = "requested"):
    states = ("requested", "processing") if status == "requested" else ("paid", "declined")
    order = Refund.id if status == "requested" else Refund.id.desc()
    q = select(Refund).join(Order).where(Refund.status.in_(states)).order_by(order).limit(100)
    return [desk_view(r, db, user) for r in db.scalars(q if user.role == "owner" else q.where(Order.shop_id == user.shop_id))]


@router.get("/refunds/{refund_id}/photo")
def refund_photo(refund_id: int, user: Staff, db: DB):
    r = db.get(Refund, refund_id)
    if not r or not r.photo:
        raise not_found("That photo")
    own_shop(user, r.order.shop_id)
    return FileResponse(photos.path(r.photo, private=True), media_type="image/webp", headers={"Cache-Control": "private, no-store"})


def lock_refund(db: Session, refund_id: int, user: User | None = None) -> tuple[Refund, Order]:
    r = db.get(Refund, refund_id)
    if not r:
        raise not_found("That refund")
    o = lock_order(db, r.order_id)
    if user:
        own_shop(user, o.shop_id)
    db.refresh(r)
    return r, o


@router.post("/refunds/{refund_id}/approve")
def approve(refund_id: int, body: Approve, user: Staff, db: DB):
    r, o = lock_refund(db, refund_id, user)
    if r.status != "requested":
        raise ApiError(409, "already_decided", "This refund was already decided.")
    if body.amount_paise > left_to_refund(db, o):
        raise ApiError(409, "too_much", f"Only {rupees(left_to_refund(db, o))} can still be refunded.")
    by_hand = not o.razorpay_payment_id or bool(body.reference)
    if by_hand and not body.reference:
        raise ApiError(422, "needs_reference", "Send the money by UPI or bank transfer, then enter its reference number.")
    r.amount_paise, r.decided_by, r.decided_at, r.decision_reason = body.amount_paise, user.id, clock.now(), None
    audit(db, user, "refund_approved", "order", o.id, {"refund_id": r.id, "amount_paise": body.amount_paise, "by_hand": by_hand})
    if by_hand:
        r.reference = body.reference
        paid(db, r, o)
    else:
        r.status, r.attempts = "processing", r.attempts + 1
        db.commit()  # saved before Razorpay is called, so a crash can never lose track of the money
        push(db, r.id)
    db.flush()
    db.refresh(r)
    return desk_view(r, db, user)


@router.post("/refunds/{refund_id}/decline")
def decline(refund_id: int, body: Decline, user: Staff, db: DB):
    r, o = lock_refund(db, refund_id, user)
    if r.status != "requested":
        raise ApiError(409, "already_decided", "This refund was already decided.")
    r.status, r.decided_by, r.decided_at, r.decision_reason = "declined", user.id, clock.now(), body.reason
    audit(db, user, "refund_declined", "order", o.id, {"refund_id": r.id})
    db.flush()
    return desk_view(r, db, user)


def paid(db: Session, r: Refund, o: Order) -> None:
    r.status, r.paid_at = "paid", clock.now()
    tell(db, o, "order_refunded", amount=rupees(r.amount_paise))


def record(db: Session, refund_id: int, result: dict) -> None:
    """Writes down what Razorpay says about a refund. Safe to repeat."""
    r, o = lock_refund(db, refund_id)
    if r.status == "processing":
        if result["status"] == "failed":
            back(r, "Razorpay could not send it")
        else:
            r.razorpay_refund_id = result["id"]
            if result["status"] == "processed":
                paid(db, r, o)
    db.commit()


def back(r: Refund, why: str) -> None:
    """Returns it to the waiting list, to try again or to pay by hand."""
    r.status, r.razorpay_refund_id, r.decision_reason = "requested", None, why[:200]


def push(db: Session, refund_id: int) -> None:
    r = db.get(Refund, refund_id)
    pay, attempt, amount = r.order.razorpay_payment_id, r.attempts, r.amount_paise
    db.commit()
    try:
        result = payments.client.refund(pay, refund_id, attempt, amount)
    except GatewayDown as e:
        log.error("refund %s: %s", refund_id, e)  # reconcile_refunds finds out what happened
        return
    except GatewayRefused as e:
        r, _ = lock_refund(db, refund_id)
        if r.status == "processing" and r.attempts == attempt:
            back(r, f"Razorpay said: {e}")
        db.commit()
        return
    record(db, refund_id, result)


def reconcile_refunds(db: Session, now: datetime) -> int:
    """After a lost answer, looks at Razorpay before ever sending money again."""
    ids = list(db.scalars(select(Refund.id).where(Refund.status == "processing", Refund.decided_at <= now - timedelta(minutes=2)).order_by(Refund.id).limit(100)))
    for key in ids:
        r = db.get(Refund, key)
        pay, known = r.order.razorpay_payment_id, r.razorpay_refund_id
        db.commit()
        try:
            there = payments.client.refunds_for_payment(pay)
        except (GatewayDown, GatewayRefused) as e:
            log.error("reconcile %s: %s", key, e)
            continue
        match = next((x for x in there if (x["id"] == known if known else x.get("status") != "failed" and (x.get("notes") or {}).get("refund_id") == str(key))), None)
        if match:
            record(db, key, match)
        elif not known:
            push(db, key)
    return len(ids)


@router.delete("/me")
def delete_account(user: Customer, response: Response, db: DB):
    user = db.scalars(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True)).one()
    mine = list(db.scalars(select(Order).where(Order.customer_id == user.id).order_by(Order.id).with_for_update()))
    if any(o.status in OPEN or any(r.status in ("requested", "processing") for r in o.refunds) for o in mine):
        raise ApiError(409, "still_open", "You have an order or refund that is not finished. You can delete your account after that.")
    for o in mine:
        o.address = dict.fromkeys(o.address, "") | {"pincode": o.address["pincode"]}
    old = [r.photo for o in mine for r in o.refunds if r.photo]
    db.execute(update(Refund).where(Refund.order_id.in_([o.id for o in mine]), Refund.requested_by == user.id).values(photo=None, reason="Removed with the account"))
    db.execute(delete(Address).where(Address.user_id == user.id))
    db.execute(delete(OtpChallenge).where(OtpChallenge.phone == user.phone))
    db.execute(delete(Message).where(Message.phone == user.phone))
    end_sessions(db, user.id)
    user.name, user.phone, user.active, user.deleted_at = None, None, False, clock.now()
    audit(db, user, "account_deleted", "user", user.id)
    db.commit()
    for name in old:
        photos.delete_photo(name, private=True)
    response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="lax")
    return {"ok": True}
