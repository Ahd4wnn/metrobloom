"""The preview on this computer: uv run python tests/preview.py

Runs the API, the background jobs and a pretend Razorpay together. /api/preview shows every account with its codes and messages.
None of this is part of the real site: it lives outside app/, and refuses to start for anything but a local development database.
"""

import hashlib
import hmac
import html
import logging
import os
import sys
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).parents[2]
PUSH = ROOT / ".devdb" / "push.key"
KEY = "preview-only"
os.environ |= {"BETA_CODES": "1", "MEDIA_DIR": str(ROOT / "media"), "SMS_PROVIDER": "console", "WHATSAPP_PROVIDER": "console", "RAZORPAY_URL": "http://127.0.0.1:8003", "RAZORPAY_KEY_ID": "rzp_test_preview", "RAZORPAY_KEY_SECRET": KEY, "RAZORPAY_WEBHOOK_SECRET": KEY}
os.chdir(ROOT / "backend")
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402
import pyotp  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, HTTPException, Response  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app import alerts, auth, clock, worker  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import DB, SessionLocal  # noqa: E402
from app.main import app as site  # noqa: E402
from app.messages import TEMPLATES  # noqa: E402
from app.models import Message, Order, Shop, User  # noqa: E402
from app.security import COOKIE, start_session  # noqa: E402
from tests import pretend_razorpay  # noqa: E402

if settings.env != "development" or make_url(settings.database_url).host not in ("127.0.0.1", "localhost"):
    sys.exit("The preview only runs with the development database on this computer.")

if not PUSH.exists():  # kept, so browsers that turned notifications on still get them after a restart
    PUSH.write_text(alerts.new_key())
settings.push_key = PUSH.read_text().strip()
alerts.working_minutes_between = lambda *_: 1  # here a notification comes at any hour; on the real site only while the shop is open

texts: dict[str, tuple[str, object]] = {}
auth.send_otp = lambda phone, code: texts.__setitem__(phone, (code, clock.now()))
JOBS = {"owner": "Owner", "manager": "Staff", "rider": "Delivery", "admin": "Admin (developer)", "customer": "Customer"}
STYLE = """body{font:16px/24px system-ui;color:#14110f;max-width:960px;margin:48px auto;padding:0 16px}h1{font-size:32px;line-height:40px;margin:0 0 8px}
h2{font-size:20px;margin:48px 0 8px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px 16px 8px 0;border-bottom:1px solid #ddd8d3;vertical-align:middle}
th{font-size:14px}.n{font-variant-numeric:tabular-nums;white-space:nowrap}form{margin:0}button{font:700 16px/24px system-ui;min-height:48px;padding:0 16px;border:1px solid #14110f;border-radius:8px;background:#fff;color:#14110f;cursor:pointer}
button:hover{background:#f4f2f0}button:focus-visible{outline:3px solid #14110f;outline-offset:2px}"""
PAY = """window.Razorpay = class { constructor(o) { this.o = o } open() {
  const d = document.createElement("dialog"), close = () => { d.close(); d.remove() };
  d.setAttribute("aria-label", "Practice payment"); d.style.cssText = "border:1px solid #14110f;border-radius:8px;padding:32px;max-width:360px;margin:auto;text-align:center";
  d.innerHTML = '<p class="t20"><b>Practice payment</b></p><p>No money moves. The real site opens Razorpay here.</p><p style="display:grid;gap:16px;margin-top:24px"><button class="btn btn-primary" data-pay>Pay</button><button class="btn" data-no>Close without paying</button></p>';
  d.querySelector("[data-pay]").onclick = async () => { const r = await fetch("/api/preview/pay/" + this.o.order_id, { method: "POST" }); close(); r.ok ? this.o.handler(await r.json()) : this.o.modal.ondismiss() };
  const no = () => { close(); this.o.modal.ondismiss() }; d.querySelector("[data-no]").onclick = no; d.oncancel = (e) => { e.preventDefault(); no() };
  document.body.append(d); d.showModal() } }"""

preview = FastAPI(lifespan=lambda _: site.router.lifespan_context(site), openapi_url=None)


@preview.get("/api/preview", response_class=HTMLResponse)
def everyone(db: DB):
    now, e, shops = clock.now(), html.escape, dict(db.execute(select(Shop.id, Shop.name)).all())
    people = sorted(db.scalars(select(User).where(User.active, User.deleted_at.is_(None))), key=lambda u: (list(JOBS).index(u.role), u.id))[:40]

    def row(u: User) -> str:
        code, at = texts.get(u.phone, ("", now))
        sms = code if code and now - at < auth.OTP_LIFE else "&ndash;"
        app = pyotp.TOTP(u.totp_secret).now() if u.totp_secret else "Not needed"
        job = JOBS[u.role] + (f", {e(shops[u.shop_id])}" if u.shop_id else "")
        return f'<tr><td>{e(u.name or "New customer")}</td><td>{job}</td><td class="n">{u.phone[3:]}</td><td class="n">{sms}</td><td class="n">{app}</td><td><form method="post" action="/api/preview/login/{u.id}"><button>Log in</button></form></td></tr>'

    known = {u.phone for u in people}
    new = "".join(f'<tr><td>New number</td><td>Customer</td><td class="n">{e(p[3:])}</td><td class="n">{c}</td><td>Not needed</td><td></td></tr>' for p, (c, at) in texts.items() if p not in known and now - at < auth.OTP_LIFE)
    sent = "".join(f'<tr><td class="n">{m.created_at.astimezone(clock.IST):%d %b, %H:%M}</td><td class="n">{e(m.phone[3:])}</td><td>{e(TEMPLATES[m.template][0].format(**m.params))}</td></tr>' for m in db.scalars(select(Message).where(~Message.app).order_by(Message.id.desc()).limit(30)))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="5"><title>Preview logins | MetroBloom</title><style>{STYLE}</style>
<h1>Preview logins</h1><p>Sample accounts on this computer only. Press Log in to go straight in, or use the phone number and codes on the <a href="/login">login page</a>. This page refreshes every 5 seconds.</p>
<table><tr><th>Name<th>Job<th>Phone<th>Text message code<th>Authenticator code<th></tr>{new}{"".join(map(row, people))}</table>
<h2>WhatsApp messages</h2><p>What the real site would send. Nothing leaves this computer.</p><table><tr><th>Time<th>To<th>Message</tr>{sent}</table></html>"""


@preview.post("/api/preview/login/{user_id}")
def log_in_as(user_id: int, db: DB):
    user = db.get(User, user_id)
    if not user or not user.active:
        raise HTTPException(404)
    token, row, life = start_session(db, user)
    row.mfa_ok = True
    r = RedirectResponse({"customer": "/", "rider": "/deliver"}.get(user.role, "/staff"), 303)
    r.set_cookie(COOKIE, token, max_age=int(life.total_seconds()), httponly=True, secure=True, samesite="lax")
    return r


@preview.get("/api/preview/pay.js")
def pay_window():
    return Response(PAY, media_type="text/javascript")


@preview.post("/api/preview/pay/{order_id}")
def pay(order_id: str):
    try:
        p = httpx.post(f"{settings.razorpay_url}/pay/{order_id}").json()["id"]
    except httpx.HTTPError:  # the preview was restarted since this order was made
        raise HTTPException(404) from None
    return {"razorpay_order_id": order_id, "razorpay_payment_id": p, "razorpay_signature": hmac.new(KEY.encode(), f"{order_id}|{p}".encode(), hashlib.sha256).hexdigest()}


preview.mount("/", site)


def sample_orders() -> None:
    """An order in every state, made through the same steps people take. Only when there are none yet."""
    with SessionLocal.begin() as db:
        if db.scalar(select(Order.id).limit(1)):
            return
        if not db.scalar(select(User).where(User.phone == "+919000000008")):
            db.add(User(phone="+919000000008", name="Vikram", role="customer"))
            db.flush()
        who = {u.name: u.id for u in db.scalars(select(User).where(User.phone.like("+9190000000%")))}
        tokens = {}
        for name, key in who.items():
            tokens[name], row, _ = start_session(db, db.get(User, key))
            row.mfa_ok, row.expires_at = True, clock.now() + timedelta(minutes=5)
    http = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=20)

    def call(name: str, method: str, path: str, body=None, **headers):
        r = http.request(method, path, json=body, headers={"Authorization": f"Bearer {tokens[name]}"} | headers)
        r.raise_for_status()
        return r.json()

    homes = {(n, c): call(n, "POST", "/addresses", {"name": n, "phone": p, "line1": "14, 2nd Cross", "line2": area, "landmark": "", "pincode": c})["id"] for n, p in (("Ananya", "9000000007"), ("Vikram", "9000000008")) for c, area in (("560038", "Indiranagar"), ("560041", "Jayanagar"))}

    def order(name: str, slug: str, stage: str, online=False, pincode="560038"):
        manager, rider = ("Meera", "Ravi") if pincode == "560038" else ("Kiran", "Joseph")
        items = [{"size_id": call(name, "GET", f"/plants/{slug}")["sizes"][0]["id"], "qty": 1}]
        total = call(name, "POST", "/quote", {"pincode": pincode, "items": items})["total_paise"]
        o = call(name, "POST", "/orders", {"items": items, "address_id": homes[name, pincode], "payment_method": "razorpay" if online else "cod", "expected_total_paise": total}, **{"Idempotency-Key": str(uuid.uuid4())})
        if online:
            call(name, "POST", "/payments/verify", pay(o["pay"]["order_id"]))
        at = f"orders/{o['number']}"
        steps = [(manager, f"/staff/{at}/confirm", {}), (manager, f"/staff/{at}/pack", {}), (manager, f"/staff/{at}/assign", {"rider_id": who[rider]}), (rider, f"/delivery/{at}/start", {})]
        for person, path, body in steps[: {"new": 0, "confirmed": 1, "packed": 2, "out": 4, "delivered": 4, "failed": 4}[stage]]:
            call(person, "POST", path, body)
        if stage == "delivered":
            call(rider, "POST", f"/delivery/{at}/complete", {"code": call(name, "GET", f"/{at}")["code"], "cash_paise": 0 if online else total})
        if stage == "failed":
            call(rider, "POST", f"/delivery/{at}/fail", {"reason": "not_home"})
        return at

    order("Ananya", "marigold", "delivered", online=True)
    order("Ananya", "snake-plant", "out")
    order("Ananya", "areca-palm", "new")
    order("Vikram", "hibiscus", "new", online=True)
    order("Vikram", "rubber-plant", "new", pincode="560041")
    order("Vikram", "croton", "packed")
    order("Vikram", "jasmine", "failed", online=True)
    for slug, online in (("croton", True), ("marigold", False)):
        call("Meera", "POST", f"/staff/{order('Vikram', slug, 'delivered', online)}/refund-request", {"amount_paise": 5000, "reason": "Two leaves were broken when it arrived"})
    logging.getLogger("metrobloom").warning("sample orders added")


def later() -> None:
    while True:
        try:
            httpx.get("http://127.0.0.1:8000/healthz", timeout=2).raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(0.5)
    sample_orders()
    worker.main()


if __name__ == "__main__":
    pretend_razorpay.serve(8003)
    threading.Thread(target=later, daemon=True).start()
    uvicorn.run(preview, host="127.0.0.1", port=8000, log_level="warning", timeout_graceful_shutdown=2)
