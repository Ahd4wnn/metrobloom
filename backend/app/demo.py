"""Sample shops, plants and people for trying things out. Never on the real site."""

import json
from datetime import time
from pathlib import Path

import pyotp
from sqlalchemy import select
from starlette.datastructures import UploadFile

from . import clock, photos
from .config import settings
from .db import SessionLocal
from .models import Category, Pincode, Plant, PlantSize, Setting, Shop, SlotTemplate, Stock, User
from .shops import generate_slots

DEMO = Path(__file__).parents[1] / "demo"
SHOPS = [("Indiranagar", "12th Main, Indiranagar", ["560038", "560008", "560075"]), ("Jayanagar", "4th Block, Jayanagar", ["560041", "560011", "560078"])]
PEOPLE = [("Asha", "owner", None), ("Meera", "manager", 0), ("Kiran", "manager", 1), ("Ravi", "rider", 0), ("Joseph", "rider", 1), ("Dev", "admin", None), ("Ananya", "customer", None)]


def picture(name: str) -> str:
    with open(DEMO / f"{name}.webp", "rb") as f:
        return photos.save_photo(UploadFile(f, filename=name))


def seed() -> list[User]:
    if settings.env == "production":
        raise SystemExit("Sample data never goes on the real site.")
    data = json.loads((DEMO / "demo.json").read_text("utf8"))
    with SessionLocal.begin() as db:
        if db.scalar(select(Shop.id).limit(1)):
            raise SystemExit("This database already has shops, so nothing was added.")
        shops = [Shop(name=n, address=a, city="Bangalore", phone="+919000000000", hours={str(d): ["09:00", "19:00"] for d in range(7)}) for n, a, _ in SHOPS]
        db.add_all(shops)
        db.flush()
        db.add_all(Pincode(code=c, shop_id=s.id) for s, (_, _, codes) in zip(shops, SHOPS, strict=True) for c in codes)
        db.add_all(SlotTemplate(shop_id=s.id, weekday=d, starts=time(a), ends=time(b), capacity=8) for s in shops for d in range(7) for a, b in ((9, 13), (13, 17)))
        db.add(Setting(key="delivery_fee_paise", value=4900))
        cats = {}
        for n, c in enumerate(data["categories"], 1):
            cats[c["id"]] = Category(slug=c["name"].lower().replace(" ", "-"), name=c["name"], intro=c["intro"], photo=picture(f"tile-{c['id']}"), home_tile=n, visible=True)
        db.add_all(cats.values())
        keep = ("name", "fact", "arrives", "light", "water", "difficulty", "pet_safe", "places")
        for n, p in enumerate(data["plants"]):
            pics = [picture(f"large-{p['photo']}"), picture(f"close-{p['photo']}")]
            row = Plant(slug=p["name"].lower().replace(" ", "-"), photos=pics, active=True, categories=[cats[c] for c in p["categories"]], **{k: p[k] for k in keep})
            row.sizes = [PlantSize(label=a, height_cm=cm, price_paise=paise, active=True) for a, cm, paise in p["sizes"]]
            db.add(row)
            db.flush()
            # The orange tree is sold out, so that state can be seen too.
            db.add_all(Stock(shop_id=s.id, size_id=z.id, available=0 if p["photo"] == "orange" else 6 + n) for s in shops for z in row.sizes)
        people = [User(phone=f"+9190000000{n:02d}", name=name, role=role, shop_id=None if at is None else shops[at].id, totp_secret=pyotp.random_base32() if role in ("owner", "admin") else None) for n, (name, role, at) in enumerate(PEOPLE, 1)]
        db.add_all(people)
        db.flush()
        generate_slots(db, clock.now())
        return people
