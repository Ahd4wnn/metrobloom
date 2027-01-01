from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import delete, exists, select
from sqlalchemy.orm import Session

from .audit import audit
from .auth import user_view
from .db import DB
from .errors import ApiError, not_found
from .fields import words
from .models import LoginSession, Order, User
from .security import Owner, Staff, normalize_phone
from .shops import shop_or_404

router = APIRouter()
JOBS = ("manager", "rider")


class NewStaff(BaseModel):
    phone: words(20)
    name: words(60)
    role: Literal["manager", "rider"]
    shop_id: int


class EditStaff(BaseModel):
    name: words(60)
    shop_id: int
    active: bool


def end_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))


def staff_view(u: User) -> dict:
    return user_view(u) | {"active": u.active}


@router.get("/staff")
def list_staff(user: Owner, db: DB):
    return [
        staff_view(u)
        for u in db.scalars(select(User).where(User.role.in_(JOBS)).order_by(User.active.desc(), User.shop_id, User.role, User.name))
    ]


@router.get("/shops/{shop_id}/riders")
def riders(shop_id: int, user: Staff, db: DB):
    return [
        {"id": u.id, "name": u.name}
        for u in db.scalars(select(User).where(User.role == "rider", User.shop_id == shop_id, User.active).order_by(User.name))
    ]


@router.post("/staff", status_code=201)
def add_staff(body: NewStaff, user: Owner, db: DB):
    phone = normalize_phone(body.phone)
    shop_or_404(db, body.shop_id)
    person = db.scalar(select(User).where(User.phone == phone).with_for_update())
    if person and (person.role != "customer" or db.scalar(select(exists().where(Order.customer_id == person.id)))):
        what = "already works here" if person.role != "customer" else "has customer orders on it, so it cannot become a staff number"
        raise ApiError(409, "phone_taken", f"That number {what}.")
    if not person:
        person = User(phone=phone)
        db.add(person)
    person.name, person.role, person.shop_id, person.active = body.name, body.role, body.shop_id, True
    db.flush()
    end_sessions(db, person.id)
    audit(db, user, "staff_added", "user", person.id, {"role": body.role, "shop_id": body.shop_id})
    return staff_view(person)


@router.patch("/staff/{user_id}")
def edit_staff(user_id: int, body: EditStaff, user: Owner, db: DB):
    person = db.scalar(select(User).where(User.id == user_id, User.role.in_(JOBS)).with_for_update())
    if not person:
        raise not_found("That person")
    shop_or_404(db, body.shop_id)
    if body.shop_id != person.shop_id and db.scalar(
        select(exists().where(Order.rider_id == person.id, Order.status.in_(("packed", "out_for_delivery"))))
    ):
        raise ApiError(409, "has_deliveries", "They still have orders to deliver for their shop. Try again when those are done.")
    audit(db, user, "staff_changed", "user", person.id, {"active": [person.active, body.active], "shop_id": [person.shop_id, body.shop_id]})
    person.name, person.shop_id, person.active = body.name, body.shop_id, body.active
    if not body.active:
        end_sessions(db, person.id)
    return staff_view(person)
