"""Tells the right shop about orders that wait to be confirmed. The dashboard hears of them through live.py and rings; other devices get a push.

A push carries no words, so Google, Apple and Mozilla learn nothing about an order. The device asks /alerts what is waiting.
"""

import base64
import json
import logging
from datetime import datetime, timedelta
from functools import cache
from urllib.parse import urlsplit

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from . import clock
from .config import settings
from .db import DB
from .errors import ApiError
from .fields import words
from .models import Order, PushDevice, Refund, Shop, User
from .security import Staff
from .shops import working_minutes_between

router = APIRouter(prefix="/alerts")
log = logging.getLogger("metrobloom")
AGAIN = timedelta(minutes=10)
# The browser gives us the address to call, so only the real push services are allowed.
SERVICES = ("fcm.googleapis.com", "push.services.mozilla.com", "push.apple.com", "notify.windows.com")


class Device(BaseModel):
    endpoint: words(1000)


@cache
def signer() -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(base64.urlsafe_b64decode(settings.push_key + "==")), ec.SECP256R1())


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def public_key() -> str | None:
    return b64(signer().public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)) if settings.push_key else None


def new_key() -> str:
    return b64(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32))


@router.get("")
def waiting(user: Staff, db: DB):
    """Orders this person may confirm, the longest wait first, and how many refunds they must decide."""
    q = select(Order).where(Order.status == "placed").options(selectinload(Order.items), selectinload(Order.shop)).order_by(Order.waiting_since, Order.id).limit(100)
    refunds = select(func.count()).select_from(Refund).join(Order).where(Refund.status == "requested")
    if user.role != "owner":
        q, refunds = q.where(Order.shop_id == user.shop_id), refunds.where(Order.shop_id == user.shop_id)
    plants = lambda o: ", ".join(f"{i.plant_name}{f' x {i.qty}' if i.qty > 1 else ''}" for i in o.items)
    return {"orders": [{"number": o.number, "shop": o.shop.name, "plants": plants(o)} for o in db.scalars(q)], "refunds": db.scalar(refunds), "key": public_key()}


@router.post("/devices")
def add_device(body: Device, user: Staff, db: DB):
    at = urlsplit(body.endpoint)
    if at.scheme != "https" or not any(at.hostname == s or (at.hostname or "").endswith(f".{s}") for s in SERVICES):
        raise ApiError(422, "bad_device", "This browser cannot get notifications.")
    q = insert(PushDevice).values(endpoint=body.endpoint, user_id=user.id, created_at=clock.now())
    db.execute(q.on_conflict_do_update(index_elements=["endpoint"], set_={"user_id": user.id}))
    return {"ok": True}


@router.delete("/devices")
def forget_device(body: Device, user: Staff, db: DB):
    db.execute(delete(PushDevice).where(PushDevice.endpoint == body.endpoint, PushDevice.user_id == user.id))
    return {"ok": True}


def push(endpoint: str, now: datetime) -> bool:
    """False when the device is gone for good."""
    at = urlsplit(endpoint)
    claims = {"aud": f"https://{at.netloc}", "exp": int((now + timedelta(hours=12)).timestamp()), "sub": settings.site_origin}
    text = ".".join(b64(json.dumps(part).encode()) for part in ({"typ": "JWT", "alg": "ES256"}, claims))
    r, s = utils.decode_dss_signature(signer().sign(text.encode(), ec.ECDSA(hashes.SHA256())))
    headers = {"Authorization": f"vapid t={text}.{b64(r.to_bytes(32) + s.to_bytes(32))}, k={public_key()}", "TTL": "600", "Urgency": "high", "Topic": "orders"}
    try:
        answer = httpx.post(endpoint, headers=headers, timeout=5)
    except httpx.HTTPError as e:
        log.error("push: %s", type(e).__name__)
        return True
    if answer.status_code >= 400:
        log.error("push: %s from %s", answer.status_code, at.hostname)
    return answer.status_code not in (404, 410)


def push_waiting(db: Session, now: datetime) -> int:
    """Once when an order arrives, then every 10 minutes until someone answers it. Never while the shop is closed."""
    if not settings.push_key:
        return 0
    due = or_(Order.alerted_at.is_(None), Order.alerted_at < Order.waiting_since, Order.alerted_at <= now - AGAIN)
    shops = set()
    for o in db.scalars(select(Order).join(Shop).where(Order.status == "placed", due).with_for_update(of=Order, skip_locked=True)):
        if working_minutes_between(o.shop, now, now + timedelta(minutes=1)):
            o.alerted_at = now
            shops.add(o.shop_id)
    who = and_(User.active, or_(User.role == "owner", and_(User.role == "manager", User.shop_id.in_(shops))))
    devices = list(db.scalars(select(PushDevice.endpoint).join(User).where(who))) if shops else []
    db.commit()  # saved before anything is sent, so slow push services never hold up an order
    gone = [e for e in devices if not push(e, now)]
    db.execute(delete(PushDevice).where(PushDevice.endpoint.in_(gone)))
    return len(devices) - len(gone)
