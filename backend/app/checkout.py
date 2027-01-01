import secrets
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from . import clock
from .config import settings
from .db import DB
from .errors import ApiError, not_found
from .fields import PincodeText, words
from .flow import WHOLE, book_soonest, order_id, order_view, stop, take, transition
from .flow import lock_order as lock
from .models import Address, Order, OrderItem, Plant, PlantSize, Stock, User
from .payments import open_payment
from .security import Customer, normalize_phone, optional_user
from .shops import available_slots, get_setting, shop_for_pincode

router = APIRouter()
PAY_WITHIN = timedelta(minutes=15)
OPEN = ("awaiting_payment", "placed", "confirmed", "packed", "out_for_delivery", "delivery_failed")


class Item(BaseModel):
    size_id: int = Field(ge=1, le=2**31 - 1)
    qty: int = Field(ge=1, le=20)


class Items(BaseModel):
    items: list[Item] = Field(max_length=30)

    @field_validator("items")
    @classmethod
    def once_each(cls, v):
        if len({i.size_id for i in v}) < len(v):
            raise ValueError("The same plant is listed twice.")
        return v


class QuoteIn(Items):
    pincode: PincodeText | None = None


class OrderIn(Items):
    address_id: int
    payment_method: Literal["razorpay", "cod"]
    expected_total_paise: int


def quote(db: Session, pincode: str | None, items: list[Item], user: User | None) -> dict:
    """The only place a price is worked out. What the browser says is never used."""
    shop = shop_for_pincode(db, pincode) if pincode else None
    if pincode and not shop:
        raise ApiError(409, "not_served", f"We do not deliver to {pincode} yet.")
    ids = [i.size_id for i in items]
    sizes = {s.id: s for s in db.scalars(select(PlantSize).where(PlantSize.id.in_(ids)).options(selectinload(PlantSize.plant)))}
    stock = dict(db.execute(select(Stock.size_id, Stock.available).where(Stock.shop_id == shop.id, Stock.size_id.in_(ids))).all()) if shop else {}
    rows, unavailable, total = [], [], 0
    for i in items:
        s = sizes.get(i.size_id)
        if not s:
            unavailable.append(i.size_id)
            continue
        left = (stock.get(s.id, 0) if shop else None) if s.active and s.plant.active else 0
        ok = left is None or left >= i.qty
        if ok:
            total += s.price_paise * i.qty
        else:
            unavailable.append(s.id)
        rows.append({"size_id": s.id, "qty": i.qty, "name": s.plant.name, "slug": s.plant.slug, "label": s.label, "height_cm": s.height_cm, "photo": next(iter(s.plant.photos), None), "price_paise": s.price_paise, "available": left, "ok": ok})
    free_from = get_setting(db, "free_delivery_from_paise")
    delivery = 0 if not total or (free_from is not None and total >= free_from) else get_setting(db, "delivery_fee_paise")
    limit = get_setting(db, "cod_limit_paise")
    online = bool(settings.razorpay_key_id)  # until Razorpay is connected, cash is the only way to pay, whatever the limit
    reason = None if not online else "online_only" if user and user.online_only else "over_limit" if total + delivery > limit else None
    return {"lines": rows, "unavailable": unavailable, "items_paise": total, "delivery_paise": delivery, "total_paise": total + delivery, "cod_allowed": reason is None, "cod_reason": reason, "cod_limit_paise": limit, "online": online, "full": bool(shop) and not available_slots(db, shop.id, clock.now())}


@router.post("/quote")
def get_quote(body: QuoteIn, db: DB, request: Request):
    return quote(db, body.pincode, body.items, optional_user(request, db))


@router.post("/orders", status_code=201)
def place_order(body: OrderIn, user: Customer, db: DB, idempotency_key: Annotated[str, Header(min_length=8, max_length=64)]):
    # One order at a time per customer, so a double tap finds the first order instead of making a second.
    user = db.scalars(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True)).one()
    if done := db.scalar(select(Order).where(Order.customer_id == user.id, Order.idempotency_key == idempotency_key)):
        return finish(db, done, user)
    if not body.items:
        raise ApiError(422, "empty_cart", "Your cart is empty.")
    if db.scalar(select(func.count()).where(Order.customer_id == user.id, Order.status.in_(OPEN))) >= 5:
        raise ApiError(409, "too_many_open", "You already have 5 orders on their way. Please wait for one to arrive.")
    address = db.scalar(select(Address).where(Address.id == body.address_id, Address.user_id == user.id))
    if not address:
        raise not_found("That address")
    q = quote(db, address.pincode, body.items, user)
    if q["unavailable"]:
        raise ApiError(409, "out_of_stock", "Some plants just sold out.", size_ids=q["unavailable"], quote=q)
    if q["total_paise"] != body.expected_total_paise:
        raise ApiError(409, "price_changed", "The total has changed. Please check it before you pay.", quote=q)
    cash = body.payment_method == "cod"
    if cash and not q["cod_allowed"]:
        raise ApiError(409, "cod_not_allowed", "Please pay online for this order.", reason=q["cod_reason"])
    if not cash and not q["online"]:
        raise ApiError(409, "online_not_ready", "Online payment is not ready yet. Please pay in cash at your door.")
    shop, now, by_id = shop_for_pincode(db, address.pincode), clock.now(), {r["size_id"]: r for r in q["lines"]}
    tax = dict(db.execute(select(PlantSize.id, Plant.tax_rate_bp).join(Plant).where(PlantSize.id.in_(by_id))).all())
    slot_id = book_soonest(db, shop.id, now)
    take(db, shop.id, [(i.size_id, i.qty) for i in body.items])
    o = Order(
        customer_id=user.id, shop_id=shop.id, slot_id=slot_id, status="awaiting_payment", payment_method=body.payment_method,
        items_paise=q["items_paise"], delivery_paise=q["delivery_paise"], total_paise=q["total_paise"],
        address={k: getattr(address, k) for k in ("name", "phone", "line1", "line2", "landmark", "pincode")},
        delivery_code=f"{secrets.randbelow(10**4):04d}", idempotency_key=idempotency_key, gstin=get_setting(db, "gstin"),
        created_at=now, expires_at=None if cash else now + PAY_WITHIN,
        items=[OrderItem(size_id=i.size_id, qty=i.qty, plant_name=by_id[i.size_id]["name"], size_label=by_id[i.size_id]["label"], price_paise=by_id[i.size_id]["price_paise"], tax_rate_bp=tax[i.size_id]) for i in body.items],
    )  # fmt: skip
    db.add(o)
    db.flush()
    if cash:
        transition(db, o, "placed", user)
    return finish(db, o, user)


def finish(db: Session, o: Order, user: User) -> dict:
    db.commit()  # never call Razorpay while holding locks
    if o.status == "awaiting_payment" and not o.razorpay_order_id:
        open_payment(db, o)
    db.refresh(o)
    return order_view(o, user)


def own_order(db: Session, number: str, user: User) -> Order:
    o = db.scalar(select(Order).where(Order.id == order_id(number), Order.customer_id == user.id))
    if not o:
        raise not_found("That order")
    return o


@router.get("/orders")
def my_orders(user: Customer, db: DB):
    return [order_view(o, user) for o in db.scalars(select(Order).where(Order.customer_id == user.id).options(*WHOLE).order_by(Order.id.desc()).limit(100))]


@router.get("/orders/{number}")
def my_order(number: str, user: Customer, db: DB):
    return order_view(own_order(db, number, user), user)


@router.post("/orders/{number}/cancel")
def cancel(number: str, user: Customer, db: DB):
    own_order(db, number, user)
    o = lock(db, number)
    if o.status == "delivery_failed":
        raise ApiError(409, "wrong_status", "The shop will contact you about this order.", status=o.status)
    stop(db, o, "cancelled", user, "customer")
    db.flush()
    db.refresh(o)
    return order_view(o, user)


# Addresses


class AddressIn(BaseModel):
    name: words(60)
    phone: words(20)
    line1: words(120)
    line2: words(120)
    landmark: words(120, 0) = ""
    pincode: PincodeText

    @field_validator("phone")
    @classmethod
    def real_phone(cls, v):
        try:
            return normalize_phone(v)
        except ApiError as e:
            raise ValueError(e.message) from None


def address_view(a: Address) -> dict:
    return {k: getattr(a, k) for k in ("id", "name", "phone", "line1", "line2", "landmark", "pincode")}


def own_address(db: Session, address_id: int, user: User) -> Address:
    a = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not a:
        raise not_found("That address")
    return a


@router.get("/addresses")
def addresses(user: Customer, db: DB):
    return [address_view(a) for a in db.scalars(select(Address).where(Address.user_id == user.id).order_by(Address.id.desc()))]


@router.post("/addresses", status_code=201)
def add_address(body: AddressIn, user: Customer, db: DB):
    if db.scalar(select(func.count()).where(Address.user_id == user.id)) >= 20:
        raise ApiError(409, "too_many", "You have 20 saved addresses. Please remove one first.")
    a = Address(user_id=user.id, **body.model_dump())
    db.add(a)
    db.flush()
    return address_view(a)


@router.put("/addresses/{address_id}")
def edit_address(address_id: int, body: AddressIn, user: Customer, db: DB):
    a = own_address(db, address_id, user)
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    return address_view(a)


@router.delete("/addresses/{address_id}")
def remove_address(address_id: int, user: Customer, db: DB):
    db.delete(own_address(db, address_id, user))
    return {"ok": True}
