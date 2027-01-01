import re
from datetime import datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Path
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import clock
from .audit import audit
from .config import settings
from .db import DB
from .errors import ApiError, not_found
from .fields import PincodeText, words
from .models import Pincode, Setting, Shop, Slot, SlotTemplate
from .security import Owner, Staff

router = APIRouter()
DEFAULTS: dict[str, Any] = {"cod_limit_paise": 200000, "delivery_fee_paise": 0, "free_delivery_from_paise": None, "gstin": None}
SOONEST, LATEST = timedelta(hours=24), timedelta(hours=72)


# Settings


def get_setting(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    return DEFAULTS[key] if row is None else row.value


class SettingsIn(BaseModel):
    cod_limit_paise: int = Field(ge=0, le=5_000_000)
    delivery_fee_paise: int = Field(ge=0, le=1_000_000)
    free_delivery_from_paise: int | None = Field(ge=0, le=100_000_000)
    gstin: str | None

    @field_validator("gstin")
    @classmethod
    def real_gstin(cls, v):
        v = (v or "").strip().upper() or None
        if v and not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", v):
            raise ValueError("A GST number has 15 letters and digits.")
        return v


@router.get("/settings")
def read_settings(user: Staff, db: DB):
    return {k: get_setting(db, k) for k in DEFAULTS}


@router.get("/delivery-info")
def delivery_info(db: DB):
    """What any visitor may know before giving an address."""
    return {k: get_setting(db, k) for k in ("delivery_fee_paise", "free_delivery_from_paise", "cod_limit_paise")} | {"online": bool(settings.razorpay_key_id)}


@router.put("/settings")
def save_settings(body: SettingsIn, user: Owner, db: DB):
    for key, new in body.model_dump().items():
        old = get_setting(db, key)
        if old != new:
            db.merge(Setting(key=key, value=new))
            audit(db, user, "setting_changed", "setting", 0, {"key": key, "old": old, "new": new})
    return body


# Shops and pincodes


class ShopIn(BaseModel):
    name: words(60)
    address: words(200)
    phone: words(20, 0) = ""
    city: words(40)
    hours: dict[str, tuple[time, time]]
    active: bool = True

    @model_validator(mode="after")
    def valid_hours(self):
        if any(d not in "0123456" or len(d) != 1 or a >= b for d, (a, b) in self.hours.items()):
            raise ValueError("Opening time must be before closing time.")
        return self

    def values(self) -> dict:
        return self.model_dump(exclude={"hours"}) | {
            "hours": {d: [a.strftime("%H:%M"), b.strftime("%H:%M")] for d, (a, b) in self.hours.items()}
        }


def shop_for_pincode(db: Session, code: str) -> Shop | None:
    return db.scalar(select(Shop).join(Pincode, Pincode.shop_id == Shop.id).where(Pincode.code == code, Shop.active))


def shop_or_404(db: Session, shop_id: int) -> Shop:
    shop = db.get(Shop, shop_id)
    if not shop:
        raise not_found("That shop")
    return shop


def shop_view(s: Shop) -> dict:
    return {k: getattr(s, k) for k in ("id", "name", "address", "phone", "city", "hours", "active")}


@router.get("/shops")
def list_shops(user: Staff, db: DB):
    codes = dict(db.execute(select(Pincode.shop_id, func.array_agg(Pincode.code)).group_by(Pincode.shop_id)).all())
    return [shop_view(s) | {"pincodes": sorted(codes.get(s.id, []))} for s in db.scalars(select(Shop).order_by(Shop.id))]


def same_name(db: Session, name: str, but: int = 0) -> None:
    if db.scalar(select(Shop.id).where(func.lower(Shop.name) == name.lower(), Shop.id != but)):
        raise ApiError(409, "name_taken", f"There is already a shop called {name}.")


@router.post("/shops", status_code=201)
def add_shop(body: ShopIn, user: Owner, db: DB):
    same_name(db, body.name)
    shop = Shop(**body.values())
    db.add(shop)
    db.flush()
    audit(db, user, "shop_added", "shop", shop.id)
    return shop_view(shop) | {"pincodes": []}


@router.put("/shops/{shop_id}")
def edit_shop(shop_id: int, body: ShopIn, user: Owner, db: DB):
    shop = shop_or_404(db, shop_id)
    same_name(db, body.name, shop_id)
    changed = [k for k, v in body.values().items() if getattr(shop, k) != v]
    for k, v in body.values().items():
        setattr(shop, k, v)
    audit(db, user, "shop_changed", "shop", shop.id, {"changed": changed})
    return shop_view(shop)


class Codes(BaseModel):
    codes: list[PincodeText] = Field(max_length=2000)


@router.put("/shops/{shop_id}/pincodes")
def save_pincodes(shop_id: int, body: Codes, user: Owner, db: DB):
    shop_or_404(db, shop_id)
    db.execute(select(func.pg_advisory_xact_lock(1)))  # one pincode change at a time
    want = set(body.codes)
    if taken := db.execute(
        select(Pincode.code, Shop.name).join(Shop, Shop.id == Pincode.shop_id).where(Pincode.code.in_(want), Pincode.shop_id != shop_id)
    ).all():
        raise ApiError(409, "pincode_taken", ", ".join(f"{c} belongs to {name}" for c, name in taken[:5]) + ". Remove it there first.")
    have = {p.code: p for p in db.scalars(select(Pincode).where(Pincode.shop_id == shop_id))}
    for c in have.keys() - want:
        db.delete(have[c])
    db.add_all(Pincode(code=c, shop_id=shop_id) for c in want - have.keys())
    audit(db, user, "pincodes_changed", "shop", shop_id, {"added": sorted(want - have.keys()), "removed": sorted(have.keys() - want)})
    return {"codes": sorted(want)}


@router.get("/pincodes/{code}")
def check_pincode(code: Annotated[str, Path(pattern=r"^[1-9][0-9]{5}$")], db: DB):
    shop = shop_for_pincode(db, code)
    return {"served": bool(shop), "shop_id": shop.id if shop else None, "city": shop.city if shop else None}


# Delivery slots


class TemplateIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    starts: time
    ends: time
    capacity: int = Field(ge=1, le=500)

    @model_validator(mode="after")
    def in_order(self):
        if self.starts >= self.ends:
            raise ValueError("A slot must start before it ends.")
        return self


class Templates(BaseModel):
    slots: list[TemplateIn] = Field(max_length=70)

    @model_validator(mode="after")
    def no_overlap(self):
        rows = sorted(self.slots, key=lambda s: (s.weekday, s.starts))
        if any(a.weekday == b.weekday and b.starts < a.ends for a, b in zip(rows, rows[1:], strict=False)):
            raise ValueError("Two slots on the same day overlap.")
        return self


def generate_slots(db: Session, now: datetime, shop_id: int | None = None, refresh: bool = False) -> int:
    """Creates the next four days of slots from each shop's weekly plan. Safe to repeat."""
    rows = []
    q = select(SlotTemplate).join(Shop, Shop.id == SlotTemplate.shop_id).where(Shop.active)
    for t in db.scalars(q if shop_id is None else q.where(SlotTemplate.shop_id == shop_id)):
        for n in range(4):
            day = now.astimezone(clock.IST).date() + timedelta(days=n)
            if day.weekday() == t.weekday and (start := clock.ist(day, t.starts)) > now:
                rows.append(
                    {"shop_id": t.shop_id, "starts_at": start, "ends_at": clock.ist(day, t.ends), "capacity": t.capacity, "booked": 0}
                )
    if not rows:
        return 0
    q = insert(Slot).values(rows)
    if refresh:
        q = q.on_conflict_do_update(
            index_elements=["shop_id", "starts_at"],
            set_={"ends_at": q.excluded.ends_at, "capacity": func.greatest(Slot.booked, q.excluded.capacity)},
        )
    else:
        q = q.on_conflict_do_nothing(index_elements=["shop_id", "starts_at"])
    return len(db.scalars(q.returning(Slot.id)).all())


def available_slots(db: Session, shop_id: int, now: datetime) -> list[Slot]:
    """Every delivery time with room that keeps the promise of 24 to 72 hours, the soonest first."""
    return list(
        db.scalars(
            select(Slot)
            .where(Slot.shop_id == shop_id, Slot.starts_at >= now + SOONEST, Slot.ends_at <= now + LATEST, Slot.booked < Slot.capacity)
            .order_by(Slot.starts_at)
        )
    )


def slot_view(s: Slot) -> dict:
    return {"id": s.id, "starts_at": s.starts_at, "ends_at": s.ends_at, "full": s.booked >= s.capacity}


@router.get("/shops/{shop_id}/slots")
def staff_slots(shop_id: int, user: Staff, db: DB):
    """The shop picks the day of every delivery: any slot still ahead."""
    return [
        slot_view(s)
        for s in db.scalars(
            select(Slot).where(Slot.shop_id == shop_id, Slot.starts_at > clock.now(), Slot.capacity > 0).order_by(Slot.starts_at)
        )
    ]


@router.get("/shops/{shop_id}/slot-templates")
def read_templates(shop_id: int, user: Owner, db: DB):
    return {
        "slots": [
            TemplateIn.model_validate(t, from_attributes=True)
            for t in db.scalars(
                select(SlotTemplate).where(SlotTemplate.shop_id == shop_id).order_by(SlotTemplate.weekday, SlotTemplate.starts)
            )
        ]
    }


@router.put("/shops/{shop_id}/slot-templates")
def save_templates(shop_id: int, body: Templates, user: Owner, db: DB):
    shop_or_404(db, shop_id)
    now = clock.now()
    for t in db.scalars(select(SlotTemplate).where(SlotTemplate.shop_id == shop_id)):
        db.delete(t)
    db.flush()
    db.add_all(SlotTemplate(shop_id=shop_id, **s.model_dump()) for s in body.slots)
    db.flush()
    # Orders already booked keep their time; nothing new can be booked into a slot that was removed.
    db.execute(update(Slot).where(Slot.shop_id == shop_id, Slot.starts_at > now).values(capacity=Slot.booked))
    generate_slots(db, now, shop_id, refresh=True)
    audit(db, user, "slots_changed", "shop", shop_id, {"slots": len(body.slots)})
    return body


def working_minutes_between(shop: Shop, start: datetime, end: datetime) -> int:
    total, day = timedelta(), start.astimezone(clock.IST).date()
    while day <= end.astimezone(clock.IST).date():
        if hours := shop.hours.get(str(day.weekday())):
            opens, closes = (clock.ist(day, time.fromisoformat(h)) for h in hours)
            total += max(timedelta(), min(end, closes) - max(start, opens))
        day += timedelta(days=1)
    return int(total.total_seconds() // 60)
