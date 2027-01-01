import os
import shutil
import tempfile
from pathlib import Path

WORKER = os.environ.get("PYTEST_XDIST_WORKER", "one")
SERVER = "postgresql://metrobloom@127.0.0.1:5544"
NAME = f"metrobloom_test_{WORKER}"
MEDIA = Path(tempfile.mkdtemp(prefix="metrobloom-media-"))
os.environ |= {"ENV": "test", "DATABASE_URL": SERVER.replace("://", "+psycopg://") + f"/{NAME}", "SITE_ORIGIN": "https://testserver", "MEDIA_DIR": str(MEDIA), "SMS_PROVIDER": "console", "WHATSAPP_PROVIDER": "console", "FIREBASE_KEY": "none", "RAZORPAY_KEY_ID": "rzp_test_x", "RAZORPAY_KEY_SECRET": "secret", "RAZORPAY_WEBHOOK_SECRET": "hook"}

import hashlib  # noqa: E402
import hmac  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from datetime import date, time, timedelta  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import clock, payments  # noqa: E402
from app import models as m  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import COOKIE, start_session  # noqa: E402

phones = itertools.count(9000000001)


@pytest.fixture(scope="session", autouse=True)
def database():
    """Every test process gets its own database, built by the real migrations."""
    with psycopg.connect(SERVER + "/postgres", autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {NAME}")
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()
    shutil.rmtree(MEDIA, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean(database):
    yield
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {', '.join(t.name for t in m.Base.metadata.sorted_tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


@pytest.fixture
def clock_at(monkeypatch):
    """clock_at(moment) stops the clock there."""
    return lambda when: monkeypatch.setattr(clock, "now", lambda: when)


def new_client(token: str | None = None) -> TestClient:
    c = TestClient(app, base_url="https://testserver", headers={"origin": "https://testserver"})
    if token:
        c.cookies.set(COOKIE, token)
    return c


@pytest.fixture
def client():
    return new_client()


@pytest.fixture
def make_user(db):
    def make(role="customer", shop=None, **k):
        u = m.User(phone=f"+91{next(phones)}", name=role.title(), role=role, shop_id=shop.id if shop else None, **k)
        db.add(u)
        db.commit()
        return u

    return make


@pytest.fixture
def login(db, make_user):
    def go(role, shop=None, user=None):
        u = user or make_user(role, shop)
        token, row, _ = start_session(db, u)
        row.mfa_ok = True
        db.commit()
        c = new_client(token)
        c.user = u
        return c

    return go


@pytest.fixture
def make_shop(db):
    codes = itertools.count(1)

    def make(pincodes=("560001",)):
        n = next(codes)
        s = m.Shop(name=f"Shop {n}", address="1 Main Road", city="Bangalore", hours={str(d): ["09:00", "18:00"] for d in range(7)})
        db.add(s)
        db.flush()
        db.add_all(m.Pincode(code=c, shop_id=s.id) for c in pincodes)
        db.commit()
        return s

    return make


@pytest.fixture
def make_size(db):
    n = itertools.count(1)

    def make(price=50000, stock=None, active=True, **plant):
        i = next(n)
        p = m.Plant(**{"slug": f"plant-{i}", "name": f"Plant {i}", "light": "bright", "water": "once_week", "difficulty": "easy", "photos": ["p"], "active": active} | plant)
        s = m.PlantSize(label="Medium", height_cm=60, price_paise=price, plant=p)
        db.add(s)
        db.flush()
        db.add_all(m.Stock(shop_id=shop.id, size_id=s.id, available=k) for shop, k in (stock or {}).items())
        db.commit()
        return s

    return make


@pytest.fixture
def make_slot(db):
    def make(shop, capacity=10, hours_ahead=30):
        start = clock.now() + timedelta(hours=hours_ahead)
        s = m.Slot(shop_id=shop.id, starts_at=start, ends_at=start + timedelta(hours=4), capacity=capacity, booked=0)
        db.add(s)
        db.commit()
        return s

    return make


def together(*calls):
    """Really at the same time, each on its own thread and connection."""
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def code(response) -> str:
    return response.json()["detail"]["code"]


API = "/api/v1"


class FakeRazorpay:
    """Remembers what it was asked to do. `down` makes every call time out; `lost` does the work but loses the answer."""

    def __init__(self):
        self.n, self.orders, self.payments, self.refunds = itertools.count(1), {}, {}, {}
        self.calls, self.down, self.lost, self.refuse, self.refund_status = [], False, False, None, "processed"

    def _call(self, name):
        self.calls.append(name)
        if self.down:
            raise payments.GatewayDown("down")

    def create_order(self, number, amount):
        self._call("create_order")
        key = f"order_{next(self.n)}"
        self.orders[key] = amount
        return key

    def pay(self, razorpay_order_id, amount=None, status="captured"):
        p = {"id": f"pay_{next(self.n)}", "order_id": razorpay_order_id, "amount": amount or self.orders[razorpay_order_id], "status": status, "fee": 1180}
        self.payments.setdefault(razorpay_order_id, []).append(p)
        return p

    def payments_for_order(self, key):
        self._call("payments_for_order")
        return self.payments.get(key, [])

    def capture(self, payment_id, amount):
        self._call("capture")
        p = next(p for ps in self.payments.values() for p in ps if p["id"] == payment_id)
        p["status"] = "captured"
        return p

    def refund(self, payment_id, refund_id, attempt, amount):
        self._call("refund")
        if self.refuse:
            raise payments.GatewayRefused(self.refuse)
        r = {"id": f"rfnd_{next(self.n)}", "amount": amount, "status": self.refund_status, "notes": {"refund_id": str(refund_id)}}
        self.refunds.setdefault(payment_id, []).append(r)
        if self.lost:
            raise payments.GatewayDown("answer lost")
        return r

    def refunds_for_payment(self, payment_id):
        self._call("refunds_for_payment")
        return self.refunds.get(payment_id, [])


@pytest.fixture(autouse=True)
def razorpay(monkeypatch):
    fake = FakeRazorpay()
    monkeypatch.setattr(payments, "client", fake)
    return fake


class World:
    """One shop with one plant for sale, and short names for what people do."""

    def __init__(self, db, login, make_shop, make_size, make_slot, razorpay, clock_at):
        clock_at(clock.ist(date(2027, 1, 6), time(10)))  # a Wednesday, 10 am
        self.db, self.login, self.razorpay, self.clock_at = db, login, razorpay, clock_at
        self.a, self.b = make_shop(["560001"]), make_shop(["560002"])
        self.size = make_size(50000, {self.a: 10, self.b: 10})
        self.slot, self.slot_b = make_slot(self.a), make_slot(self.b)
        self.customer, self.manager, self.owner = login("customer"), login("manager", self.a), login("owner")
        self.rider = login("rider", self.a)
        self.keys = itertools.count(1)

    def later(self, **k):
        self.clock_at(clock.now() + timedelta(**k))

    def body(self, c=None, qty=1, method="cod", total=None, size=None, pincode="560001"):
        c, size = c or self.customer, size or self.size
        a = c.post(f"{API}/addresses", json={"name": "Ananya", "phone": "9845012345", "line1": "14, 2nd Cross", "line2": "Indiranagar", "pincode": pincode}).json()
        return {"items": [{"size_id": size.id, "qty": qty}], "address_id": a["id"], "payment_method": method, "expected_total_paise": size.price_paise * qty if total is None else total}

    def send(self, c=None, key=None, **k):
        c = c or self.customer
        return c.post(f"{API}/orders", json=self.body(c, **k), headers={"Idempotency-Key": key or f"test-key-{next(self.keys)}"})

    def order(self, c=None, **k) -> str:
        r = self.send(c, **k)
        assert r.status_code == 201, r.text
        return r.json()["number"]

    def row(self, number) -> m.Order:
        self.db.rollback()
        self.db.expire_all()
        return self.db.get(m.Order, int(number[3:]))

    def stock(self, shop=None, size=None) -> int:
        self.db.rollback()
        self.db.expire_all()
        return self.db.get(m.Stock, ((shop or self.a).id, (size or self.size).id)).available

    def booked(self, slot=None) -> int:
        self.db.rollback()
        self.db.expire_all()
        return self.db.get(m.Slot, (slot or self.slot).id).booked

    def count(self, model, **k) -> int:
        self.db.rollback()
        return self.db.query(model).filter_by(**k).count()

    def pay(self, number, **k):
        """The customer pays, and the browser tells us."""
        o = self.row(number)
        p = self.razorpay.pay(o.razorpay_order_id, **k)
        return self.verify(o.razorpay_order_id, p["id"])

    def verify(self, order_id, payment_id, signature=None):
        good = hmac.new(b"secret", f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        return self.customer.post(f"{API}/payments/verify", json={"razorpay_order_id": order_id, "razorpay_payment_id": payment_id, "razorpay_signature": signature or good})

    def webhook(self, payment, event_id="evt_1", signature=None):
        raw = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": payment}}}).encode()
        sign = signature or hmac.new(b"hook", raw, hashlib.sha256).hexdigest()
        return TestClient(app, base_url="https://testserver").post(f"{API}/webhooks/razorpay", content=raw, headers={"x-razorpay-signature": sign, "x-razorpay-event-id": event_id})

    def staff(self, number, action, who=None, **body):
        return (who or self.manager).post(f"{API}/staff/orders/{number}/{action}", json=body)

    def ride(self, number, action, who=None, **body):
        return (who or self.rider).post(f"{API}/delivery/orders/{number}/{action}", json=body)

    def out(self, number=None, **k) -> str:
        """An order all the way to the delivery person's hands."""
        number = number or self.order(**k)
        for r in (self.staff(number, "confirm"), self.staff(number, "pack"), self.staff(number, "assign", rider_id=self.rider.user.id), self.ride(number, "start")):
            assert r.status_code == 200, r.text
        return number

    def delivered(self, number=None, **k) -> str:
        number = self.out(number, **k)
        o = self.row(number)
        r = self.ride(number, "complete", code=o.delivery_code, cash_paise=o.total_paise if o.payment_method == "cod" else 0)
        assert r.status_code == 200, r.text
        return number


@pytest.fixture
def world(db, login, make_shop, make_size, make_slot, razorpay, clock_at):
    return World(db, login, make_shop, make_size, make_slot, razorpay, clock_at)
