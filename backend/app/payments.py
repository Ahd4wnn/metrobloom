import hashlib
import hmac
import json
import logging
import secrets
from datetime import datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import clock
from .audit import audit
from .config import settings
from .db import DB
from .errors import ApiError, not_found
from .flow import book_soonest, create_refund_request, lines, lock_order, order_view, release, take, transition
from .models import Order, RazorpayEvent
from .security import Customer

router = APIRouter()
log = logging.getLogger("metrobloom")


class GatewayDown(Exception):
    """We do not know whether it worked."""


class GatewayRefused(Exception):
    """Razorpay answered, and said no."""


class RazorpayClient:
    def call(self, method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
        try:
            r = httpx.request(method, settings.razorpay_url + path, json=body, headers=headers, auth=(settings.razorpay_key_id, settings.razorpay_key_secret), timeout=15)
        except httpx.HTTPError as e:
            raise GatewayDown(type(e).__name__) from None
        if r.status_code >= 500 or r.status_code in (409, 429):
            raise GatewayDown(str(r.status_code))
        if r.status_code >= 400:
            raise GatewayRefused(r.json().get("error", {}).get("description", str(r.status_code)) if "json" in r.headers.get("content-type", "") else str(r.status_code))
        return r.json()

    def create_order(self, number: str, amount_paise: int) -> str:
        capture = {"capture": "automatic", "capture_options": {"automatic_expiry_period": 60, "manual_expiry_period": 1440, "refund_speed": "normal"}}
        # Razorpay refuses a receipt it has seen, so each attempt has its own ending.
        body = {"amount": amount_paise, "currency": "INR", "receipt": f"{number}-{secrets.token_hex(3)}", "notes": {"order": number}, "payment": capture}
        return self.call("POST", "/orders", body)["id"]

    def payments_for_order(self, razorpay_order_id: str) -> list[dict]:
        return self.call("GET", f"/orders/{razorpay_order_id}/payments")["items"]

    def capture(self, payment_id: str, amount_paise: int) -> dict:
        return self.call("POST", f"/payments/{payment_id}/capture", {"amount": amount_paise, "currency": "INR"})

    def refund(self, payment_id: str, refund_id: int, attempt: int, amount_paise: int) -> dict:
        key = {"X-Refund-Idempotency": f"metrobloom-refund-{refund_id}-{attempt}"}
        return self.call("POST", f"/payments/{payment_id}/refund", {"amount": amount_paise, "notes": {"refund_id": str(refund_id)}}, key)

    def refunds_for_payment(self, payment_id: str) -> list[dict]:
        return self.call("GET", f"/payments/{payment_id}/refunds?count=100")["items"]


client = RazorpayClient()


def open_payment(db: Session, o: Order) -> None:
    try:
        rzp = client.create_order(o.number, o.total_paise)
    except (GatewayDown, GatewayRefused) as e:
        log.error("razorpay order for %s: %s", o.number, e)
        raise ApiError(502, "payment_unavailable", "Online payment is not working right now. Please try again in a minute.") from None
    db.execute(update(Order).where(Order.id == o.id, Order.razorpay_order_id.is_(None)).values(razorpay_order_id=rzp).execution_options(synchronize_session=False))
    db.commit()


def signed(secret: str, message: bytes, signature: str) -> bool:
    return hmac.compare_digest(hmac.new(secret.encode(), message, hashlib.sha256).hexdigest().encode(), signature.encode())


def mark_paid(db: Session, key: int, payment_id: str, amount_paise: int, fee_paise: int) -> None:
    """Safe to call again and again for the same payment."""
    o = lock_order(db, key)
    if o.razorpay_payment_id == payment_id:
        return
    if o.razorpay_payment_id or amount_paise != o.total_paise or o.payment_method != "razorpay":
        audit(db, None, "payment_mismatch", "order", o.id, {"payment_id": payment_id, "amount_paise": amount_paise})
        log.error("payment %s does not fit order %s", payment_id, o.number)
        return
    o.razorpay_payment_id, o.paid_paise, o.gateway_fee_paise, o.paid_at = payment_id, amount_paise, fee_paise, clock.now()
    audit(db, None, "payment_received", "order", o.id, {"payment_id": payment_id, "amount_paise": amount_paise})
    if o.status == "cancelled" and o.reason == "unpaid":  # paid after the 15 minutes: carry on if everything is still free
        try:
            with db.begin_nested():
                slot_id = book_soonest(db, o.shop_id, clock.now())
                take(db, o.shop_id, lines(o))
            o.slot_id = slot_id
            o.status, o.reason, o.closed_at = "awaiting_payment", None, None
        except ApiError:
            pass
    if o.status == "awaiting_payment":
        transition(db, o, "placed", None)
    else:
        create_refund_request(db, o, amount_paise, "Paid after the order was cancelled", None)


def settle(db: Session, o: Order) -> bool:
    """Asks Razorpay itself whether this order was paid."""
    db.commit()
    paid = client.payments_for_order(o.razorpay_order_id)
    found = next((p for p in paid if p["status"] in ("captured", "refunded")), None)
    if not found and (held := next((p for p in paid if p["status"] == "authorized"), None)):
        found = client.capture(held["id"], held["amount"])
    if found:
        mark_paid(db, o.id, found["id"], found["amount"], found.get("fee") or 0)
        db.commit()
    return bool(found)


class Verify(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


@router.post("/payments/verify")
def verify(body: Verify, user: Customer, db: DB):
    o = db.scalar(select(Order).where(Order.razorpay_order_id == body.razorpay_order_id, Order.customer_id == user.id))
    if not o:
        raise not_found("That order")
    if not signed(settings.razorpay_key_secret, f"{o.razorpay_order_id}|{body.razorpay_payment_id}".encode(), body.razorpay_signature):
        raise ApiError(400, "bad_signature", "We could not check that payment.")
    try:
        settle(db, o)
    except (GatewayDown, GatewayRefused) as e:  # Razorpay's own message to us, or the worker, will finish it
        log.error("settle %s: %s", o.number, e)
    db.refresh(o)
    return order_view(o, user)


async def raw_body(request: Request) -> bytes:
    return await request.body()


@router.post("/webhooks/razorpay")
def webhook(request: Request, body: Annotated[bytes, Depends(raw_body)], db: DB):
    if not signed(settings.razorpay_webhook_secret, body, request.headers.get("x-razorpay-signature", "")):
        raise ApiError(400, "bad_signature", "Bad signature.")
    event = json.loads(body)
    event_id = request.headers.get("x-razorpay-event-id") or hashlib.sha256(body).hexdigest()
    if not db.execute(insert(RazorpayEvent).values(event_id=event_id).on_conflict_do_nothing()).rowcount:
        return {"ok": True}
    if event.get("event") in ("payment.captured", "order.paid"):
        p = event["payload"]["payment"]["entity"]
        key = db.scalar(select(Order.id).where(Order.razorpay_order_id == p.get("order_id"))) if p.get("order_id") else None
        if key:
            mark_paid(db, key, p["id"], p["amount"], p.get("fee") or 0)
    return {"ok": True}


def expire_unpaid(db: Session, now: datetime) -> int:
    done = 0
    due = db.execute(select(Order.id, Order.razorpay_order_id).where(Order.status == "awaiting_payment", Order.expires_at <= now).order_by(Order.id).limit(200)).all()
    for key, rzp in due:
        o = db.get(Order, key)
        try:
            if rzp and settle(db, o):
                continue
        except (GatewayDown, GatewayRefused) as e:
            log.error("expire %s: %s", o.number, e)
            continue  # never give plants away while the money is uncertain
        o = lock_order(db, key)
        if o.status == "awaiting_payment":
            o.reason = "unpaid"
            transition(db, o, "cancelled", None)
            release(db, o)
            done += 1
        db.commit()
    return done
