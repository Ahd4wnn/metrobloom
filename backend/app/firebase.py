"""Shows order updates on the phones of people who are logged in to the app.

Google brings them, so they hold an order's number, day and amount, and never a name, an address or the code for the door.
"""

import json
import logging
import time
from functools import cache
from pathlib import Path

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import clock
from .alerts import b64
from .config import settings
from .db import DB
from .fields import words
from .models import AppPhone, LoginSession, Message, User
from .security import Anyone, Login

router = APIRouter()
log = logging.getLogger("metrobloom")
TOKEN_URL = "https://oauth2.googleapis.com/token"
APP = {
    "order_placed": ("We have your order", "We will tell you the day when the shop confirms it. Order {number}."),
    "order_confirmed": ("Your order is confirmed", "It comes on {when}. Order {number}."),
    "out_for_delivery": ("Your plants are on the way", "Order {number} has left the shop."),
    "order_delivered": ("Your plants have arrived", "Order {number} is delivered."),
    "delivery_failed": ("We could not deliver your plants", "The shop will contact you with a new time. Order {number}."),
    "order_cancelled": ("Your order is cancelled", "{refund} Order {number}."),
    "order_refunded": ("Your refund is sent", "We have sent back {amount} for order {number}."),
}
_held: tuple[str, float] = ("", 0)


class Phone(BaseModel):
    token: words(1000)


@router.post("/me/phone")
def add_phone(body: Phone, user: Anyone, row: Login, db: DB):
    """Belongs to this login, so logging out, or the end of the login, also ends the updates."""
    q = insert(AppPhone).values(token=body.token, session_hash=row.token_hash, created_at=clock.now())
    db.execute(q.on_conflict_do_update(index_elements=["token"], set_={"session_hash": row.token_hash}))
    return {"ok": True}


@cache
def key() -> dict | None:
    file = Path(settings.firebase_key)
    return json.loads(file.read_text()) if file.is_file() else None


def _access() -> str:
    """Google gives a pass for one hour in exchange for a note signed with our key."""
    global _held
    now, k = int(time.time()), key()
    if _held[1] < now + 60:
        claims = {"iss": k["client_email"], "scope": "https://www.googleapis.com/auth/firebase.messaging", "aud": TOKEN_URL, "iat": now, "exp": now + 3600}
        text = ".".join(b64(json.dumps(part).encode()) for part in ({"alg": "RS256", "typ": "JWT"}, claims))
        signed = serialization.load_pem_private_key(k["private_key"].encode(), None).sign(text.encode(), padding.PKCS1v15(), hashes.SHA256())
        r = httpx.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": f"{text}.{b64(signed)}"}, timeout=10)
        r.raise_for_status()
        _held = (r.json()["access_token"], now + r.json()["expires_in"])
    return _held[0]


def phones(db: Session, phone: str) -> list[str]:
    q = select(AppPhone.token).join(LoginSession).join(User).where(User.phone == phone, User.active, LoginSession.expires_at > clock.now())
    return list(db.scalars(q))


def deliver(db: Session, m: Message) -> None:
    title, text = (t.format(**m.params) for t in APP[m.template])
    failed = reached = 0
    for token in phones(db, m.phone):
        # A newer update takes the place of the one before it, because both carry the order's number as their tag.
        look = {"channel_id": "updates", "tag": m.params["number"]}
        body = {"token": token, "notification": {"title": title, "body": text}, "data": {"order": m.params["number"]}, "android": {"priority": "HIGH", "ttl": "43200s", "notification": look}}
        r = httpx.post(f"https://fcm.googleapis.com/v1/projects/{key()['project_id']}/messages:send", headers={"Authorization": f"Bearer {_access()}"}, json={"message": body}, timeout=10)
        if "UNREGISTERED" in r.text:  # the app was removed from that phone
            db.execute(delete(AppPhone).where(AppPhone.token == token))
        elif r.is_error:
            log.error("app notification: %s", r.status_code)
            failed += 1
        else:
            reached += 1
    if failed and not reached:  # trying again after one phone got it would tell that person twice
        raise RuntimeError("no phone was reached")
