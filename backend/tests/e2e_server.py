"""A whole MetroBloom for the browser tests: its own database, sample data and a pretend Razorpay. Port 8001."""

import itertools
import json
import os
import shutil
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).parents[2]
SERVER, NAME, MEDIA = "postgresql://metrobloom@127.0.0.1:5544", "metrobloom_e2e", ROOT / ".devdb/e2e-media"
os.environ |= {"ENV": "test", "BETA_CODES": "1", "DATABASE_URL": f"{SERVER.replace('://', '+psycopg://')}/{NAME}", "SITE_ORIGIN": "http://localhost:5174", "MEDIA_DIR": str(MEDIA), "SMS_PROVIDER": "console", "WHATSAPP_PROVIDER": "console", "FIREBASE_KEY": "none", "RAZORPAY_URL": "http://127.0.0.1:8002", "RAZORPAY_KEY_ID": "rzp_test_x", "RAZORPAY_KEY_SECRET": "secret", "RAZORPAY_WEBHOOK_SECRET": "hook"}
shutil.rmtree(MEDIA, ignore_errors=True)
os.chdir(ROOT / "backend")
sys.path.insert(0, str(ROOT / "backend"))

import psycopg  # noqa: E402
import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from openpyxl import Workbook  # noqa: E402

from tests import pretend_razorpay  # noqa: E402

ids = itertools.count(1)

if __name__ == "__main__":
    with psycopg.connect(SERVER + "/postgres", autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {NAME}")
    command.upgrade(Config("alembic.ini"), "head")
    from sqlalchemy import func, select, update

    from app import alerts, auth, clock, sheets
    from app.config import settings
    from app.db import SessionLocal
    from app.demo import seed
    from app.main import app
    from app.models import Slot, Stock, User
    from app.monitoring import record_system_stats
    from app.security import start_session

    settings.push_key = alerts.new_key()
    people, tokens = seed(), {}
    with SessionLocal.begin() as db:
        # Enough for many test runs, with one full delivery time so that state is always there to look at.
        db.execute(update(Stock).where(Stock.available > 0).values(available=5000))
        db.execute(update(Slot).values(capacity=5000))
        first = select(func.min(Slot.id)).where(Slot.starts_at >= clock.now() + timedelta(hours=24)).group_by(Slot.shop_id)
        db.execute(update(Slot).where(Slot.id.in_(first)).values(capacity=1, booked=1))
        record_system_stats(db, clock.now())  # the worker does not run here, but its numbers have a page
        for u in people:
            token, row, _ = start_session(db, u)
            row.mfa_ok = True
            tokens[u.name] = {"token": token, "totp": u.totp_secret, "phone": u.phone[3:], "id": u.id}
    (ROOT / "web/e2e/.people.json").write_text(json.dumps(tokens))

    codes = {}
    auth.send_otp = lambda phone, code: codes.__setitem__(phone[3:], code)

    @app.get("/test/code/{phone}")
    def last_code(phone: str):
        return {"code": codes[phone]}

    @app.get("/test/people")
    def sample_people():
        """The phone tests cannot read the file above."""
        return tokens

    @app.post("/test/stock/{size_id}/{left}")
    def set_stock(size_id: int, left: int):
        with SessionLocal.begin() as db:
            db.execute(update(Stock).where(Stock.size_id == size_id).values(available=left))

    @app.post("/test/sheet")
    def excel_file(rows: list[list]):
        book = Workbook()
        for row in rows:
            book.active.append(row)
        return sheets.answer(book, "products")

    @app.post("/test/customer")
    def new_customer():
        """Each test gets its own customer, so tests never disturb each other."""
        with SessionLocal.begin() as db:
            u = User(phone=f"+9198{next(ids):08d}", name="Ananya", role="customer")
            db.add(u)
            db.flush()
            return {"token": start_session(db, u)[0], "phone": u.phone[3:]}

    pretend_razorpay.serve(8002)
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning", timeout_graceful_shutdown=2)
