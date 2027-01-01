import re
from typing import Literal

from fastapi import APIRouter, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import photos
from .audit import audit
from .db import DB
from .errors import ApiError, not_found
from .fields import PincodeText, words
from .models import AuditLog, Category, Pincode, Plant, PlantCategory, PlantSize, Shop, Stock, User
from .security import Owner, Staff, own_shop
from .shops import shop_or_404

router = APIRouter()
PAGE = 24
NEEDS = {
    "shade": Plant.light != "full_sun",
    "dry": Plant.water == "rare",
    "pets": Plant.pet_safe,
    "first": Plant.difficulty == "easy",
    "budget": Plant.sizes.any(and_(PlantSize.active, PlantSize.price_paise < 50000)),
    "tall": Plant.sizes.any(and_(PlantSize.active, PlantSize.height_cm >= 90)),
}


# What customers see


def stock_at(db: Session, shop_id: int | None, plants: list[Plant]) -> dict[int, int]:
    ids = [s.id for p in plants for s in p.sizes]
    return dict(db.execute(select(Stock.size_id, Stock.available).where(Stock.shop_id == shop_id, Stock.size_id.in_(ids))).all()) if shop_id else {}


def plant_view(p: Plant, stock: dict[int, int] | None, staff: bool = False) -> dict:
    keep = ["id", "slug", "name", "fact", "arrives", "description", "light", "water", "difficulty", "pet_safe", "places", "photos"]
    return (
        {k: getattr(p, k) for k in keep + (["tax_rate_bp", "active", "version"] if staff else [])}
        | {
            "categories": [{"id": c.id, "slug": c.slug, "name": c.name} for c in p.categories if staff or c.visible],
            "sizes": [
                {"id": s.id, "label": s.label, "height_cm": s.height_cm, "price_paise": s.price_paise}
                | ({"active": s.active} if staff else {})
                | {"available": None if stock is None else stock.get(s.id, 0)}
                for s in p.sizes
                if staff or s.active
            ],
        }
    )


def find_plants(db: Session, page: int, *where):
    q = select(Plant).where(*where)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = list(db.scalars(q.options(selectinload(Plant.sizes), selectinload(Plant.categories)).order_by(Plant.id).limit(PAGE).offset((page - 1) * PAGE)))
    return rows, total


def matches(q: str, visible_only: bool = True):
    cat = Plant.categories.any(and_(Category.name.icontains(q, autoescape=True), Category.visible if visible_only else True))
    return or_(Plant.name.icontains(q, autoescape=True), cat)


@router.get("/plants")
def list_plants(db: DB, pincode: PincodeText | None = None, category: str | None = None, need: str | None = None, place: Literal["balcony", "terrace", "garden"] | None = None, q: words(60, 0) | None = None, page: int = 1):
    where = [Plant.active]
    if category:
        where.append(Plant.categories.any(and_(Category.slug == category, Category.visible)))
    if need:
        where.append(NEEDS.get(need, False))
    if place:
        where.append(Plant.places.contains([place]))
    if q:
        where.append(matches(q))
    rows, total = find_plants(db, min(max(page, 1), 10_000), *where)
    shop_id = served_by(db, pincode)
    stock = stock_at(db, shop_id, rows) if shop_id else None
    return {"plants": [plant_view(p, stock) for p in rows], "total": total, "page_size": PAGE}


@router.get("/needs")
def needs(db: DB):
    """One plant to show for each shortcut on the home page, a different one each time if there are enough."""
    fitting = {key: db.execute(select(Plant.id, Plant.name, Plant.photos).where(Plant.active, fits).order_by(Plant.id).limit(len(NEEDS))).all() for key, fits in NEEDS.items()}
    shown = {}
    # The shortcuts with the fewest plants choose first.
    for key, rows in sorted(fitting.items(), key=lambda kv: len(kv[1])):
        if rows:
            shown[key] = next((r for r in rows if r not in shown.values()), rows[0])
    return [{"id": key, "name": p.name, "photo": p.photos[0]} for key, p in shown.items()]


def served_by(db: Session, pincode: str | None) -> int | None:
    return db.scalar(select(Shop.id).join(Pincode, Pincode.shop_id == Shop.id).where(Pincode.code == pincode, Shop.active)) if pincode else None


@router.get("/plants/{slug}")
def read_plant(slug: str, db: DB, pincode: PincodeText | None = None):
    p = db.scalar(select(Plant).where(Plant.slug == slug, Plant.active))
    if not p:
        raise not_found("That plant")
    shop_id = served_by(db, pincode)
    return plant_view(p, stock_at(db, shop_id, [p]) if shop_id else None)


has_plants = exists().where(PlantCategory.category_id == Category.id, PlantCategory.plant_id == Plant.id, Plant.active)


@router.get("/categories")
def list_categories(db: DB):
    q = select(Category).where(Category.visible, has_plants).order_by(Category.home_tile.nulls_last(), Category.name)
    return [{k: getattr(c, k) for k in ("id", "slug", "name", "intro", "photo", "home_tile")} for c in db.scalars(q)]


# What the owner and managers change, for every shop


class SizeIn(BaseModel):
    id: int | None = None
    label: words(20)
    height_cm: int = Field(ge=1, le=1000)
    price_paise: int = Field(ge=100, le=10_000_000)
    active: bool = True


class PlantIn(BaseModel):
    version: int = 0
    name: words(60)
    fact: words(32, 0) = ""
    arrives: words(40, 0) = ""
    description: words(2000, 0) = ""
    light: Literal["full_sun", "bright", "low"]
    water: Literal["two_days", "twice_week", "once_week", "rare"]
    difficulty: Literal["easy", "medium", "hard"]
    pet_safe: bool = False
    places: list[Literal["balcony", "terrace", "garden"]] = []
    tax_rate_bp: int = Field(default=0, ge=0, le=2800)
    photos: list[str] = Field(default=[], max_length=12)
    active: bool = False
    category_ids: list[int] = Field(max_length=30)
    sizes: list[SizeIn] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def no_repeats(self):
        labels = [s.label.lower() for s in self.sizes if s.active]
        if len(set(labels)) < len(labels):
            raise ValueError("Two sizes have the same name.")
        self.places = list(dict.fromkeys(self.places))
        return self


def slug_for(db: Session, model, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "item"
    used, n = set(db.scalars(select(model.slug).where(model.slug.startswith(base, autoescape=True)))), 1
    while (slug := base if n == 1 else f"{base}-{n}") in used:
        n += 1
    return slug


def name_free(db: Session, model, name: str, but: int = 0) -> None:
    if db.scalar(select(model.id).where(func.lower(model.name) == name.lower(), model.id != but)):
        raise ApiError(409, "name_taken", f"{name} already exists.")


def fresh(db: Session, model, row_id: int, version: int):
    row = db.scalar(select(model).where(model.id == row_id).with_for_update())
    if not row:
        raise not_found("That product" if model is Plant else "That category")
    if row.version != version:
        raise ApiError(409, "changed_elsewhere", "Someone else changed this while you were editing. Your text is still here. Open the page again to see their change.")
    row.version += 1
    return row


def staff_plant(db: Session, p: Plant, user: User) -> dict:
    db.flush()
    db.refresh(p)
    return plant_view(p, stock_at(db, user.shop_id, [p]) if user.shop_id else None, staff=True)


def apply(db: Session, p: Plant, body: PlantIn) -> dict:
    """Puts the form on the plant and returns what changed, for the log."""
    changes = {}
    for k in ("name", "fact", "arrives", "description", "light", "water", "difficulty", "pet_safe", "places", "tax_rate_bp", "photos", "active"):
        old, new = getattr(p, k), getattr(body, k)
        if old != new:
            changes[k] = [len(old or []), len(new)] if k == "photos" else [old, new]
            setattr(p, k, new)
    cats = list(db.scalars(select(Category).where(Category.id.in_(body.category_ids)).order_by(Category.id)))
    if len(cats) != len(set(body.category_ids)):
        raise not_found("One of those categories")
    if {c.id for c in p.categories} != {c.id for c in cats}:
        changes["categories"] = [[c.name for c in p.categories], [c.name for c in cats]]
        p.categories = cats
    have, sent = {s.id: s for s in p.sizes}, set()
    for s in body.sizes:
        if s.id is None:
            p.sizes.append(PlantSize(label=s.label, height_cm=s.height_cm, price_paise=s.price_paise, active=s.active))
            changes.setdefault("sizes", []).append({"added": s.label, "price": s.price_paise, "height": s.height_cm})
            continue
        if not (row := have.get(s.id)):
            raise not_found("One of those sizes")
        sent.add(s.id)
        diff = {k: [getattr(row, k), getattr(s, k)] for k in ("label", "height_cm", "price_paise", "active") if getattr(row, k) != getattr(s, k)}
        if diff:
            changes.setdefault("sizes", []).append({"size": row.label} | diff)
            for k, (_, new) in diff.items():
                setattr(row, k, new)
    for gone in have.keys() - sent:  # never deleted, so old orders stay right
        if have[gone].active:
            have[gone].active = False
            changes.setdefault("sizes", []).append({"size": have[gone].label, "active": [True, False]})
    if p.active and not p.photos:
        raise ApiError(409, "needs_photo", "Add a photo before customers can see this.")
    if p.active and not any(s.active for s in p.sizes):
        raise ApiError(409, "needs_size", "Add a size before customers can see this.")
    return changes


@router.get("/staff/plants")
def staff_plants(user: Staff, db: DB, q: words(60, 0) = "", category: int | None = None, page: int = 1):
    where = [matches(q, visible_only=False)] if q else []
    if category:
        where.append(Plant.categories.any(Category.id == category))
    rows, total = find_plants(db, min(max(page, 1), 10_000), *where)
    stock = stock_at(db, user.shop_id, rows) if user.shop_id else None
    return {"plants": [plant_view(p, stock, staff=True) for p in rows], "total": total, "page_size": PAGE}


@router.get("/staff/plants/{plant_id}")
def staff_read_plant(plant_id: int, user: Staff, db: DB):
    p = db.get(Plant, plant_id)
    if not p:
        raise not_found("That product")
    return staff_plant(db, p, user)


@router.post("/plants", status_code=201)
def add_plant(body: PlantIn, user: Staff, db: DB):
    name_free(db, Plant, body.name)
    if body.photos:
        raise ApiError(422, "bad_input", "Save the product first, then add photos.")
    p = Plant(slug=slug_for(db, Plant, body.name), version=1)
    db.add(p)
    with db.no_autoflush:
        apply(db, p, body)
    db.flush()
    audit(db, user, "plant_added", "plant", p.id, {"name": body.name, "sizes": [[s.label, s.price_paise] for s in body.sizes]})
    return staff_plant(db, p, user)


@router.put("/plants/{plant_id}")
def edit_plant(plant_id: int, body: PlantIn, user: Staff, db: DB):
    name_free(db, Plant, body.name, plant_id)
    p = fresh(db, Plant, plant_id, body.version)
    if not set(body.photos) <= set(p.photos):
        raise ApiError(422, "bad_input", "One of those photos is not on this product.")
    if changes := apply(db, p, body):
        audit(db, user, "plant_changed", "plant", p.id, {"name": p.name, "changes": changes})
    return staff_plant(db, p, user)


@router.post("/plants/{plant_id}/photos")
def add_photo(plant_id: int, photo: UploadFile, user: Staff, db: DB):
    p = db.scalar(select(Plant).where(Plant.id == plant_id).with_for_update())
    if not p:
        raise not_found("That product")
    if len(p.photos) >= 12:
        raise ApiError(409, "too_many_photos", "A product can have 12 photos. Remove one first.")
    p.photos = [*p.photos, photos.save_photo(photo)]
    p.version += 1
    audit(db, user, "photo_added", "plant", p.id, {"name": p.name})
    return staff_plant(db, p, user)


class CategoryIn(BaseModel):
    version: int = 0
    name: words(40)
    intro: words(160, 0) = ""
    home_tile: int | None = Field(default=None, ge=1, le=5)
    visible: bool = False


def category_view(c: Category, count: int) -> dict:
    return {k: getattr(c, k) for k in ("id", "slug", "name", "intro", "photo", "home_tile", "visible", "version")} | {"plants": count}


def plants_in(db: Session, category_id: int) -> int:
    return db.scalar(select(func.count()).select_from(PlantCategory).join(Plant).where(PlantCategory.category_id == category_id, Plant.active))


@router.get("/staff/categories")
def staff_categories(user: Staff, db: DB):
    counts = dict(db.execute(select(PlantCategory.category_id, func.count()).join(Plant).where(Plant.active).group_by(PlantCategory.category_id)).all())
    return [category_view(c, counts.get(c.id, 0)) for c in db.scalars(select(Category).order_by(Category.home_tile.nulls_last(), Category.name))]


@router.post("/categories", status_code=201)
def add_category(body: CategoryIn, user: Staff, db: DB):
    name_free(db, Category, body.name)
    c = Category(slug=slug_for(db, Category, body.name), name=body.name, intro=body.intro, version=1)
    db.add(c)
    db.flush()
    audit(db, user, "category_added", "category", c.id, {"name": c.name})
    return category_view(c, 0)


@router.put("/categories/{category_id}")
def edit_category(category_id: int, body: CategoryIn, user: Staff, db: DB):
    name_free(db, Category, body.name, category_id)
    db.execute(select(func.pg_advisory_xact_lock(2)))  # tiles swap, so one change at a time
    c = fresh(db, Category, category_id, body.version)
    count = plants_in(db, c.id)
    if body.visible and not c.visible and not count:
        raise ApiError(409, "category_empty", "Add a product to this category first.")
    tile = body.home_tile if body.visible else None
    if tile and not c.photo:
        raise ApiError(409, "needs_photo", "Add a photo to this category before giving it a place on the home page.")
    if tile and tile != c.home_tile and (other := db.scalar(select(Category).where(Category.home_tile == tile))):
        other.home_tile, other.version = c.home_tile, other.version + 1
    before = {k: getattr(c, k) for k in ("name", "intro", "home_tile", "visible")}
    c.name, c.intro, c.home_tile, c.visible = body.name, body.intro, tile, body.visible
    audit(db, user, "category_changed", "category", c.id, {"name": c.name, "changes": {k: [v, getattr(c, k)] for k, v in before.items() if v != getattr(c, k)}})
    return category_view(c, count)


@router.post("/categories/{category_id}/photo")
def category_photo(category_id: int, photo: UploadFile, user: Staff, db: DB):
    c = db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if not c:
        raise not_found("That category")
    c.photo, c.version = photos.save_photo(photo), c.version + 1
    audit(db, user, "photo_added", "category", c.id, {"name": c.name})
    return category_view(c, plants_in(db, c.id))


# Stock belongs to one shop


class StockIn(BaseModel):
    available: int = Field(ge=0, le=100_000)
    expected: int = Field(ge=0)


@router.put("/shops/{shop_id}/stock/{size_id}")
def set_stock(shop_id: int, size_id: int, body: StockIn, user: Staff, db: DB):
    own_shop(user, shop_id)
    shop_or_404(db, shop_id)
    size = db.get(PlantSize, size_id)
    if not size:
        raise not_found("That size")
    row = db.scalar(select(Stock).where(Stock.shop_id == shop_id, Stock.size_id == size_id).with_for_update())
    now_there = row.available if row else 0
    if now_there != body.expected:
        raise ApiError(409, "stock_changed", f"An order came in. There are {now_there} left now, not {body.expected}.", available=now_there)
    if row:
        row.available = body.available
    else:
        db.add(Stock(shop_id=shop_id, size_id=size_id, available=body.available))
    if now_there != body.available:
        audit(db, user, "stock_changed", "stock", size_id, {"shop_id": shop_id, "name": f"{size.plant.name}, {size.label}", "available": [now_there, body.available]})
    return {"available": body.available}


@router.get("/shops/{shop_id}/stock")
def read_stock(shop_id: int, user: Staff, db: DB):
    q = select(PlantSize, Plant.name, Plant.photos, func.coalesce(Stock.available, 0)).join(Plant).outerjoin(Stock, and_(Stock.size_id == PlantSize.id, Stock.shop_id == shop_id)).where(PlantSize.active).order_by(Plant.name, PlantSize.height_cm)
    return [{"size_id": s.id, "plant_id": s.plant_id, "name": n, "label": s.label, "height_cm": s.height_cm, "photo": next(iter(ph), None), "available": a} for s, n, ph, a in db.execute(q)]


@router.get("/catalog/changes")
def changes(user: Owner, db: DB, page: int = 1):
    q = select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.actor_id).where(AuditLog.entity.in_(("plant", "category", "stock"))).order_by(AuditLog.id.desc())
    rows = db.execute(q.limit(51).offset((min(max(page, 1), 10_000) - 1) * 50)).all()
    return {"changes": [{"id": a.id, "at": a.at, "who": who, "action": a.action, "detail": a.detail} for a, who in rows[:50]], "more": len(rows) > 50}
