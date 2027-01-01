import logging
from datetime import datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import clock, firebase
from .config import settings
from .models import Message

log = logging.getLogger("metrobloom")
RETRY_MINUTES = (1, 5, 30, 120)
# The words WhatsApp must approve, with the values each one takes in order.
TEMPLATES = {
    "order_placed": ("We have your order {number}. It comes in 24 to 72 hours. We will tell you the day when the shop confirms it.", ("number",)),
    "order_confirmed": ("Your order {number} is confirmed for {when}.", ("number", "when")),
    "out_for_delivery": ("Your plants are on the way. Give {rider} this code at your door: {code}. Order {number}.", ("number", "rider", "code")),
    "order_delivered": ("Order {number} is delivered. If a plant is damaged, send us a photo within 24 hours: {link}", ("number", "link")),
    "delivery_failed": ("We could not deliver order {number}. The shop will contact you with a new time.", ("number",)),
    "order_cancelled": ("Order {number} is cancelled. {refund}", ("number", "refund")),
    "order_refunded": ("We have sent back {amount} for order {number}.", ("number", "amount")),
    "owner_unconfirmed": ("Order {number} at {shop} has waited 2 working hours and is not confirmed.", ("number", "shop")),
}


def enqueue(db: Session, phone: str | None, template: str, params: dict, order_id: int | None) -> None:
    """Saved together with the change it reports, so a change that fails never sends a message."""
    if phone:
        order = {k: params[k] for k in TEMPLATES[template][1]}
        new = {"phone": phone, "template": template, "order_id": order_id, "next_try_at": clock.now(), "created_at": clock.now()}
        db.add(Message(params=order, **new))
        if template in firebase.APP and firebase.key() and firebase.phones(db, phone):
            used = " ".join(firebase.APP[template])
            db.add(Message(params={k: v for k, v in order.items() if f"{{{k}}}" in used}, app=True, **new))


def deliver(m: Message) -> None:
    text, names = TEMPLATES[m.template]
    if settings.whatsapp_provider == "console":
        log.warning("WhatsApp to %s: %s", m.phone, text.format(**m.params))
        return
    values = [{"type": "text", "text": str(m.params[n])} for n in names]
    r = httpx.post(
        f"https://graph.facebook.com/v23.0/{settings.whatsapp_phone_id}/messages",
        headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        json={"messaging_product": "whatsapp", "to": m.phone.lstrip("+"), "type": "template", "template": {"name": m.template, "language": {"code": "en"}, "components": [{"type": "body", "parameters": values}]}},
        timeout=10,
    )
    r.raise_for_status()


def send_due_messages(db: Session, now: datetime) -> int:
    sent = 0
    for _ in range(50):
        m = db.scalar(select(Message).where(Message.status == "queued", Message.next_try_at <= now).order_by(Message.next_try_at, Message.id).limit(1).with_for_update(skip_locked=True))
        if not m:
            break
        m.attempts += 1
        try:
            firebase.deliver(db, m) if m.app else deliver(m)
            m.status = "sent"
            sent += 1
        except Exception as e:  # any trouble means: try again later
            log.error("%s message %s: %s", "app" if m.app else "whatsapp", m.id, type(e).__name__)
            if m.attempts > len(RETRY_MINUTES):
                m.status = "failed"
            else:
                m.next_try_at = now + timedelta(minutes=RETRY_MINUTES[m.attempts - 1])
        db.commit()
    return sent
