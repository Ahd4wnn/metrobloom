# MetroBloom Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the backend, customer website, staff dashboard and delivery screens so MetroBloom can take and deliver real plant orders in Bangalore.

**Architecture:** One FastAPI service owns every rule and is the only thing that touches PostgreSQL. One React app, rendered on the server, contains the shop, `/staff` and `/delivery`. One background worker process sends messages, releases unpaid orders and raises alerts, using PostgreSQL as its queue.

**Tech Stack:** Python 3.13, uv, FastAPI, SQLAlchemy 2 (sync), psycopg 3, Alembic, pytest + pytest-xdist; Node 22, React 19, React Router 8 (framework mode, SSR), TypeScript, Vitest, Playwright + axe; PostgreSQL 18; Nginx + systemd.

**Spec:** `docs/superpowers/specs/2026-12-31-metrobloom-design.md`

## Status and changes made while building

Tasks 1 to 17 are built and tested. Nothing is committed yet, so the commit steps are open. Tasks 18 and 19 (server, staging, launch checks) have not started.

Where the build differs from the text below, this list is right:

- **Height picture:** one common plant picture for every product, scaled to the size's height in cm. Shop staff only enter the cm.
- **"Not sure what to pick?":** `GET /needs` gives each shortcut a different plant that fits it. `need=tall` is one of the shortcuts.
- **Plants are saved whole:** `PUT /plants/{id}` sends the plant with its `version`, sizes and categories.
- **Website types** are written by hand in `web/app/lib/types.ts`.
- **Order numbers** come from the order's id. **Delivery fee and cash limit** are public at `/delivery-info`.
- **Page addresses:** staff pages are `/staff/...`, delivery is `/deliver`. Admin pages are `/staff/live`, `/staff/health` and `/staff/crashes`. Customers who must pay online are listed on `/staff/people`.
- **Tests:** all website tests are Playwright, in `web/e2e/`. There is no Vitest.
- **The shop picks the delivery day (2027-01-01):** `POST /orders` has no `slot_id`; `book_soonest` holds a place. `POST /staff/orders/{n}/confirm {slot_id?}` and `/day {slot_id}` set the day. The public `GET /slots` is gone, and `/quote` says `full`. A customer's order has `slot: null` until it is confirmed.
- **"Manager" is "Staff" on every screen (2027-01-01).** The role in the database and API is still `manager`. A shop has any number of them.
- **Shop staff decide refunds** for their own shop. `/refunds` shows them only those.
- **Live updates:** triggers (migration 0003) announce every order and refund change with `pg_notify('live', …)`. `app/live.py` listens and tells open pages over `GET /live` (server-sent events), which says only that something changed. `web/app/lib/live.ts` shares one connection between tabs; `useLive()` reloads the page's data, and pages still ask every 30 seconds as a backup. Nginx: HTTP/2, no buffering or caching for `/api/v1/live`, `proxy_read_timeout` over 60s, a limit on connections per visitor. Uvicorn needs `--timeout-graceful-shutdown 5`, or open pages hold up a restart. The apps can use the same address.
- **Order alerts:** `app/alerts.py`, `web/app/staff/alarm.tsx`, `web/public/sw.js`. The server needs `PUSH_KEY`, made once with `uv run python -m app.cli create-push-key`; a new key means everyone turns alerts on again. Nginx must send `/sw.js` with `Cache-Control: no-cache`.
- **Crash reports:** `app/crashes.py`, `web/app/lib/crash.ts`, `web/app/entry.server.tsx`. Nginx must limit `POST /api/v1/crashes` per visitor, because it is open to everyone.
- **For the Android and iOS plans:** order alerts with sound and notifications (Firebase and Apple), and crash reports to `POST /crashes` with source `android` or `ios`.
- **Preview:** `uv run python tests/preview.py` in `backend/`, then in `web/` `npm run dev` with `VITE_PAY_SCRIPT=http://localhost:5173/api/preview/pay.js`. Logins, codes and messages are at `http://localhost:5173/api/preview`. None of it is in `app/`, so it never reaches the server.

## Global Constraints

- No Docker. Everything runs on the owner's VPS under systemd behind Nginx.
- Money is integer paise. Never use floats for money.
- Times are stored in UTC (`timestamptz`). Days, weeks (Monday start) and months are calculated in `Asia/Kolkata`.
- All API paths start with `/api/v1`, except `/healthz`.
- Every permission is checked on the server.
- Errors return `{"detail": {"code": "<snake_case>", "message": "<plain English>"}}`. Wrong state or lost race is 409, not allowed is 403, not found is 404.
- Main colour is orange (`#FF5500`) with white text on it, always 20px bold or larger. Full palette and rules: `docs/design/brand.md`.
- Every screen follows spec section 5A and the design system from Task 13. No screen invents its own colours, spacing, buttons or gradients.
- English only. No live tracking, coupons, reviews or marketing messages.
- Secrets come from environment variables. `.env` is in `.gitignore`.
- Audit entries never contain names, phone numbers or addresses, because they cannot be edited later.
- Library versions are the latest stable at install time and pinned by `uv.lock` and `package-lock.json`.
- Use Razorpay test keys only until launch.

## Review Focus

1. **Double tap on "Place order" or a dropped connection:** one order, not two. (Task 6)
2. **Price changes while a plant is in the cart:** the customer sees the new total before paying. (Task 6)
3. **Customer cancels while the manager packs:** one action wins, the other gets a clear message. (Task 8)
4. **Phone typed as `098450 12345` or `+91 98450-12345`:** same account. (Task 2)
5. **Order delivered at 00:30 India time:** counts on that day, not the day before. (Task 11)

## File Structure

```
backend/
  app/main.py        app creation, routers, error format
  app/config.py      Settings from environment
  app/db.py          engine, get_db()
  app/models.py      every table
  app/security.py    phone, hashing, sessions, role checks
  app/audit.py       audit()
  app/auth.py  shops.py  staff.py  catalog.py  checkout.py  payments.py
  app/orders.py  delivery.py  refunds.py  messages.py  reports.py  monitoring.py
  app/worker.py      background loop
  app/cli.py         create-owner, create-admin, seed-demo
  migrations/        Alembic
  tests/             conftest.py + one test file per module
web/
  app/routes.ts  app/root.tsx  app/styles.css
  app/lib/{api,cart,money}.ts
  app/ui/            shared design components
  app/shop/  app/staff/  app/delivery/
  tests/             Vitest;  e2e/  Playwright
deploy/              nginx.conf, systemd units, deploy.sh, backup.sh, restore-check.sh
scripts/devdb.ps1    private development database
```

## Data Model (all created in Task 1)

| Table | Columns that matter |
|---|---|
| `users` | phone (unique, null after deletion), name, role `customer/owner/manager/rider/admin`, shop_id, active, totp_secret, totp_last_step, cod_refusals, online_only, deleted_at |
| `otp_challenges` | phone, code_hash, ip, expires_at, attempts, used_at, created_at |
| `sessions` | token_hash (key), user_id, mfa_ok, expires_at |
| `settings` | key, value (JSON) |
| `shops` | name, address, city, hours (JSON: weekday → open/close), active |
| `pincodes` | code (key, 6 digits), shop_id |
| `categories` | slug (unique), name (unique ignoring case), intro, photo, home_tile (1 to 5, unique, null if not on the home page), visible, version |
| `plants` | slug (unique), name, fact, description, light, water, difficulty, pet_safe, places (JSON: `balcony/terrace/garden`), tax_rate_bp, photos (JSON), active, version |
| `plant_categories` | (plant_id, category_id) key |
| `plant_sizes` | plant_id, label, height_cm `CHECK > 0`, price_paise, active |
| `stock` | (shop_id, size_id) key, available `CHECK >= 0`; the number excludes reserved plants |
| `slot_templates` | shop_id, weekday, start, end, capacity |
| `slots` | shop_id, starts_at, ends_at, capacity, booked `CHECK booked <= capacity`; unique (shop_id, starts_at) |
| `addresses` | user_id, name, phone, line1, line2, landmark, pincode |
| `orders` | number (`MB-000001`), customer_id, shop_id, slot_id, status, payment_method `razorpay/cod`, items_paise, delivery_paise, total_paise, address copy, delivery_code, code_attempts, rider_id, fail_reason, idempotency_key (unique per customer), razorpay_order_id, razorpay_payment_id, paid_paise, gateway_fee_paise, cash_collected_paise, handover_id, gstin (copied when placed, null if not registered), expires_at, escalated_at, and placed/paid/confirmed/delivered times |
| `order_items` | order_id, size_id, plant_name, size_label, price_paise, qty, tax_rate_bp |
| `refunds` | order_id, amount_paise, reason, photo, status `requested/declined/processing/paid/failed`, requested_by, decided_by, decision_reason, razorpay_refund_id, reference, paid_at |
| `cash_handovers` | rider_id, shop_id, manager_id, expected_paise, received_paise, difference_paise, note, at |
| `messages` | phone, template, params, order_id, status `queued/sent/failed`, attempts, next_try_at |
| `razorpay_events` | event_id (key) |
| `audit_log` | actor_id, action, entity, entity_id, detail (JSON), at; a database trigger blocks UPDATE and DELETE |
| `request_stats` | (minute, route) key, count, errors, total_ms, max_ms |
| `system_stats` | minute, cpu, memory, disk, db_bytes |

Order statuses: `awaiting_payment, placed, confirmed, packed, out_for_delivery, delivered, delivery_failed, rejected, cancelled`.

**Lock order everywhere:** order row, then slot, then stock rows by ascending `size_id`. This prevents deadlocks.

---

# Part A: Backend

### Task 1: Foundation, database and test setup

**Files:** Create `.gitignore`, `.env.example`, `scripts/devdb.ps1`, `backend/pyproject.toml`, `backend/app/{main,config,db,models,audit}.py`, `backend/migrations/`, `backend/tests/{conftest,test_foundation}.py`

**Interfaces produced:**
- `get_db() -> Iterator[Session]`: commits on success, rolls back on error
- `audit(db, actor: User | None, action: str, entity: str, entity_id: int, detail: dict = {}) -> None`
- `ApiError(status: int, code: str, message: str)`
- `get_setting(db, key: str)` with defaults `cod_limit_paise=200000`, `delivery_fee_paise=0`, `free_delivery_from_paise=null`, `gstin=null`
- Test fixtures: `db`, `client`, `login(role, shop=None) -> TestClient`, `make_shop(pincodes=["560001"])`, `make_size(price=50000, stock={shop: 5})`, `make_slot(shop, capacity=10, hours_ahead=30)`

- [ ] **Step 1:** `git init`, then create `.gitignore` covering `.env`, `.devdb/`, `node_modules/`, `.venv/`, `media/`, `build/`.
- [ ] **Step 2:** Write `scripts/devdb.ps1`. It uses `D:\PostgreSQL\bin` (overridable with `PG_BIN`) to `initdb` a private cluster in `.devdb/` on port **5544**, local connections only, then starts it and creates `metrobloom_dev`. It must not touch the existing service on 5432. Running it twice is safe.
- [ ] **Step 3:** Write the failing tests:

```python
def test_health_checks_database(client):
    assert client.get("/healthz").json() == {"ok": True}

def test_stock_cannot_go_negative(db, make_shop, make_size):
    size = make_size(stock={make_shop(): 0})
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE stock SET available = -1 WHERE size_id = :s"), {"s": size.id})

def test_audit_log_cannot_be_changed(db):
    audit(db, None, "test", "order", 1)
    db.flush()
    with pytest.raises(DBAPIError):
        db.execute(text("DELETE FROM audit_log"))
```

- [ ] **Step 4:** Run `uv run pytest -n auto`. Expected: FAIL, app missing.
- [ ] **Step 5:** Write the models, first migration (including the audit trigger) and app. Each pytest-xdist worker gets its own database, built by running the real migrations, so tests run in parallel safely.
- [ ] **Step 6:** Run `uv run pytest -n auto`. Expected: PASS. Run `uv run alembic check`. Expected: no new operations.
- [ ] **Step 7:** Commit: `foundation: api, database and tests`

### Task 2: Login and permissions

**Files:** Create `backend/app/{security,auth,cli}.py`, `backend/tests/test_auth.py`

**Interfaces produced:**
- `normalize_phone(raw: str) -> str` returning `+91XXXXXXXXXX`, or raising `ApiError(422, "bad_phone", ...)`
- `current_user(...) -> User` and `require(*roles) -> Depends`
- `POST /auth/otp {phone}`, `POST /auth/verify {phone, code}` → `{user, mfa_required}`, `POST /auth/totp {code}`, `POST /auth/logout`, `GET /me`
- `send_otp(phone, code)`: MSG91 in production, printed to the console when `SMS_PROVIDER=console`
- CLI: `python -m app.cli create-owner|create-admin --phone --name`, which prints the authenticator setup key once

**Rules:** 6-digit OTP from `secrets`, stored hashed, valid 5 minutes, 5 attempts, single use. Limits: 5 per phone per hour and 100 per IP per hour (Indian mobile users often share an IP). Session is a random token stored hashed, sent as an `HttpOnly; Secure; SameSite=Lax` cookie or `Authorization: Bearer` for the later apps. It lasts 30 days for customers and 12 hours for staff. Unsafe requests using the cookie must have a matching `Origin`. Owner and admin have no access until TOTP passes; a TOTP code works once, with 5 tries per 15 minutes.

- [ ] **Step 1:** Write the failing tests:

```python
@pytest.mark.parametrize("raw", ["9845012345", "098450 12345", "+91 98450-12345"])
def test_phone_formats_are_one_account(raw):
    assert normalize_phone(raw) == "+919845012345"

def test_otp_expires_and_locks(client, clock, sent_otps): 
    # after 5 wrong codes the right one fails; after 5 minutes the right one fails
    ...
def test_sixth_otp_in_an_hour_is_429(client): ...
def test_owner_blocked_until_totp(client, owner):  # GET /me -> 403 code "mfa_required"
    ...
def test_deactivated_staff_is_logged_out(login, db):  # next request -> 401
    ...
def test_cookie_post_from_other_origin_is_403(login): ...
```

Each `...` body performs exactly the action in its name or comment and asserts the stated status or code.

- [ ] **Step 2:** Run `uv run pytest tests/test_auth.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement the interfaces above.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit: `login with otp, staff second factor, roles`

### Task 3: Shops, pincodes, slots, staff and settings

**Files:** Create `backend/app/{shops,staff}.py`, `backend/tests/test_shops.py`

**Interfaces produced:**
- `shop_for_pincode(db, code: str) -> Shop | None`
- `available_slots(db, shop_id: int, now: datetime) -> list[Slot]`: starts at least 24 hours ahead, ends within 72 hours, not full
- `generate_slots(db, now) -> int`: creates slots for the next 4 days from templates; safe to repeat
- `working_minutes_between(shop, start, end) -> int`
- Public: `GET /pincodes/{code}` → `{served, shop_id, city}`, `GET /slots?pincode=`
- Owner only: create/edit `/shops`, `/shops/{id}/pincodes`, `/shops/{id}/slot-templates`, `/staff`, `/settings`

**Rules:** Assigning a pincode that belongs to another shop returns 409 `pincode_taken`. Staff created here can only be manager or rider, and need a shop. All changes are audited.

- [ ] **Step 1:** Write failing tests with these assertions: slot at 23h and one ending at 73h are hidden, slot at 30h is shown, full slot is hidden; `generate_slots` twice returns `0` the second time; a pincode cannot join two shops; a manager calling any owner endpoint gets 403; deactivating staff deletes their sessions; `working_minutes_between` from 17:00 to 10:00 next day with hours 09:00–18:00 is `120`.
- [ ] **Step 2:** Run `uv run pytest tests/test_shops.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `shops, pincodes, slots, staff, settings`

### Task 4: Plants, photos and stock

**Files:** Create `backend/app/catalog.py`, `backend/tests/test_catalog.py`

**Interfaces produced:**
- Public: `GET /plants?pincode=&category=&q=&page=` (24 per page), `GET /plants/{slug}?pincode=`, `GET /categories`
- Owner or any manager: create/edit `/plants`, `/plants/{id}/sizes`, `/plants/{id}/photos`, `/categories`; edits send `version`
- Owner: `GET /catalog/changes?page=`
- Owner or own-shop manager: `PUT /shops/{shop_id}/stock/{size_id} {available, expected}`
- `save_photo(file, private: bool = False) -> str`

**Rules:** Photos accept JPEG, PNG or WebP up to 10 MB and are re-encoded to WebP at 1600px and 480px, which removes location data. Private photos are served only through a permission-checked endpoint. Without a pincode, plants show without stock. Stock edits send the number the manager was looking at (`expected`); if an order changed it meanwhile, return 409 `stock_changed`. Plant and category edits with an old `version` return 409 `changed_elsewhere`. Nothing is deleted, only hidden. Giving a category a home tile that is in use swaps the two. A category with no active plants cannot be made visible (409 `category_empty`).

- [ ] **Step 1:** Write failing tests: search for `100%` and `_` treats them as plain text; inactive plants are hidden; a manager updating another shop's stock gets 403; stale `expected` gets 409; a text file renamed `.jpg` gets 422; a saved photo has no EXIF; price and stock changes appear in the audit log with old and new values; a manager of either shop can add a plant and change its price, while a rider and a customer get 403; `Fruit Trees` is refused when `Fruit trees` exists; two categories never share a home tile; showing an empty category gets 409; an old `version` gets 409 and changes nothing; a hidden plant still shows its name in an old order.
- [ ] **Step 2:** Run `uv run pytest tests/test_catalog.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Add `cli seed-demo`: 2 shops, 5 categories, the 12 plants in `web/app/design/data.ts`, slots and one user per role. It refuses to run when `ENV=production`.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `plants, photos, stock`

### Task 5: Messages and background worker

**Files:** Create `backend/app/{messages,worker}.py`, `backend/tests/test_messages.py`

**Interfaces produced:**
- `enqueue(db, phone: str, template: str, params: dict, order_id: int | None) -> None`: saved in the same transaction as the change it reports
- Templates: `order_placed, order_confirmed, out_for_delivery, order_delivered, delivery_failed, order_cancelled, order_refunded, owner_unconfirmed`
- `send_due_messages(db, now) -> int`
- `worker.JOBS: list[tuple[int, Callable]]` (seconds between runs, function); later tasks append to it

**Rules:** WhatsApp Cloud API, or console when `WHATSAPP_PROVIDER=console`. Retry after 1, 5, 30 and 120 minutes, then mark `failed`. Rows are claimed with `FOR UPDATE SKIP LOCKED`. One failing job is logged and never stops the others.

- [ ] **Step 1:** Write failing tests: a provider error leaves the message `queued` with `next_try_at` one minute later; the fifth failure sets `failed`; a rolled-back change sends nothing; a job that raises does not stop the next job.
- [ ] **Step 2:** Run `uv run pytest tests/test_messages.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Register `send_due_messages` (5s) and `generate_slots` (1h).
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `message queue and worker`

### Task 6: Checkout with cash on delivery

**Files:** Create `backend/app/checkout.py`, `backend/tests/test_checkout.py`

**Interfaces produced:**
- `reserve(db, shop_id, slot_id, items: list[tuple[int, int]]) -> None`, raising 409 `out_of_stock` (with the size ids) or `slot_full`
- `release(db, order: Order) -> None`
- `POST /quote {pincode, items}` → `{lines, unavailable, items_paise, delivery_paise, total_paise, cod_allowed, cod_reason}`
- `POST /orders {items, address_id, slot_id, payment_method, expected_total_paise}` with an `Idempotency-Key` header
- `/addresses` create, edit, delete and list; `GET /orders` and `GET /orders/{number}` for the customer

**Rules:** The server works out the price, delivery fee and shop from the address pincode. If the total differs from `expected_total_paise`, return 409 `price_changed` with a new quote. Stock is taken with `UPDATE stock SET available = available - :q WHERE available >= :q`. Cash needs total ≤ `cod_limit_paise` and `online_only = false`. Quantity per line is 1–20. The delivery code is 4 random digits. The order shows tax lines only when it has a `gstin`; the tax is worked out from inside the displayed price.

- [ ] **Step 1:** Write the failing tests:

```python
def test_last_plant_sells_once(two_customers, make_order_body):
    # real parallel requests in two threads, stock = 1
    codes = run_together(lambda c: c.post("/api/v1/orders", **make_order_body(c)).status_code, two_customers)
    assert sorted(codes) == [201, 409]

def test_same_key_makes_one_order(customer, body):
    a = customer.post("/api/v1/orders", json=body, headers={"Idempotency-Key": "k1"}).json()
    b = customer.post("/api/v1/orders", json=body, headers={"Idempotency-Key": "k1"}).json()
    assert a["number"] == b["number"]

def test_cod_limit_is_inclusive(customer, order_of):
    assert order_of(200000, "cod").status_code == 201
    assert order_of(200001, "cod").json()["detail"]["code"] == "cod_not_allowed"
```

Also: changed price returns `price_changed` and creates no order; a full slot leaves stock unchanged; an address outside the area returns `not_served`; another customer's address or order returns 404; with no GST number the order has no tax lines, and with one a ₹118 item at 18% shows ₹18 tax.

- [ ] **Step 2:** Run `uv run pytest tests/test_checkout.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run again, then run the last-plant test 20 times with `--count 20` (pytest-repeat). Expected: PASS every time.
- [ ] **Step 5:** Commit: `checkout, reservations, cash orders`

### Task 7: Razorpay payments

**Files:** Create `backend/app/{payments,refunds}.py`, `backend/tests/test_payments.py`

**Interfaces produced:**
- `mark_paid(db, order_id, payment_id, amount_paise, fee_paise) -> None`: safe to call repeatedly
- `create_refund_request(db, order, amount_paise, reason, actor, photo=None) -> Refund`
- `POST /payments/verify {razorpay_order_id, razorpay_payment_id, razorpay_signature}`, `POST /webhooks/razorpay`
- `expire_unpaid(db, now) -> int`
- `RazorpayClient` with `create_order`, `payments_for_order`, `refund`, `refunds_for_payment`; replaced by a fake in tests

**Rules:** Read the current Razorpay docs before coding. The webhook signature is checked against the raw body using the webhook secret. The amount must equal the order total. Create the Razorpay order after our order is saved, never while holding database locks. Orders expire after 15 minutes; before releasing one, ask Razorpay whether it was paid, so a lost message never loses a payment. A late payment tries `reserve` again; if that fails, the order stays cancelled and a full refund request is created.

- [ ] **Step 1:** Write failing tests: a bad signature gets 400 and changes nothing; the same webhook 3 times records one payment and queues one `order_placed`; verify and webhook arriving together record one payment; a wrong amount is not accepted as paid and is audited; an expired unpaid order returns stock and slot; late payment with stock becomes `placed`; late payment without stock creates one refund request; expiry when Razorpay reports paid marks it paid instead; expiry when Razorpay is unreachable leaves the order for the next run.
- [ ] **Step 2:** Run `uv run pytest tests/test_payments.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Register `expire_unpaid` (30s).
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `razorpay payments`

### Task 8: Shop order handling

**Files:** Create `backend/app/orders.py`, `backend/tests/test_orders.py`

**Interfaces produced:**
- `ALLOWED: dict[str, set[str]]`, the only list of permitted status changes
- `transition(db, order_id, to: str, actor, **fields) -> Order`: locks the row, checks `ALLOWED`, audits and queues the message
- `order_view(order, viewer: User) -> dict`: the only place that hides personal details
- `GET /staff/orders?status=&shop=&after=`, `GET /staff/orders/{number}`
- `POST /staff/orders/{number}/confirm | reject {reason} | pack | assign {rider_id} | move {shop_id, slot_id}`, `POST /orders/{number}/cancel`
- `alert_unconfirmed(db, now) -> int`

**Rules:** Managers act only on their own shop; the owner acts on any. Only the owner moves orders, only before packing, and the order returns to `placed`. The assigned rider must be active and in the order's shop. Reject and cancel release stock and slot, and create a refund request if paid. Managers see other shops' orders with phone and address set to null. Admin also sees the name masked. An order unconfirmed for 120 working minutes alerts the owner once.

- [ ] **Step 1:** Write the failing tests:

```python
@pytest.mark.parametrize("action", ["confirm", "reject", "pack", "assign"])
def test_manager_cannot_act_on_other_shop(login, order_a, shop_b, action):
    r = login("manager", shop_b).post(f"/api/v1/staff/orders/{order_a.number}/{action}", json=BODY[action])
    assert r.status_code == 403

def test_manager_sees_other_shop_without_contact(login, order_a, shop_b):
    o = login("manager", shop_b).get(f"/api/v1/staff/orders/{order_a.number}").json()
    assert o["status"] == "placed" and o["phone"] is None and o["address"] is None

def test_cancel_and_pack_together_one_wins(confirmed_order, customer, manager):
    codes = run_together_each([lambda: cancel(customer), lambda: pack(manager)])
    assert sorted(codes) == [200, 409]
```

Also: move fails with nothing changed when the new shop lacks stock; move returns the old shop's stock and slot; rejecting a paid order creates one refund request, and a cash order none; the alert is sent once and respects shop hours; customer cancel after packing gets 409.

- [ ] **Step 2:** Run `uv run pytest tests/test_orders.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Register `alert_unconfirmed` (60s).
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `shop order handling`

### Task 9: Delivery and cash

**Files:** Create `backend/app/delivery.py`, `backend/tests/test_delivery.py`

**Interfaces produced:**
- `GET /delivery/orders`, `POST /delivery/orders/{number}/start | complete {code, cash_paise} | fail {reason}`
- `POST /staff/orders/{number}/complete-override {reason, cash_paise}`
- `POST /staff/orders/{number}/reschedule {slot_id, write_off: {item_id: qty}}`
- `POST /staff/orders/{number}/cancel-failed {restock: {item_id: qty}}`
- `GET /staff/cash`, `POST /staff/cash/handover {rider_id, order_numbers, received_paise, note}`
- Owner: `GET /customers/blocked`, `POST /customers/{id}/allow-cash`
- `cash_with_riders(db, shop_id: int | None) -> list[{rider_id, paise, orders}]`

**Rules:** Cash collected must equal the order total. The manager override works only after 5 wrong codes. Fail reasons are `not_home, wrong_address, refused, plant_damaged, other`. The second `refused` cash order sets `online_only`; the owner lifting it also resets the count. Written-off plants on a reschedule are replaced from stock. Cancelling a failed order that was paid online creates a refund request. A handover names its orders, so cash collected while the manager is counting is never swallowed. A difference needs a note. Riders lose the customer's details once the order leaves their hands.

- [ ] **Step 1:** Write failing tests: another rider's order gets 404; wrong code adds one attempt and stays `out_for_delivery`; the sixth try gets 409 `code_locked` even when right; override before 5 failures gets 409; cash of ₹499 on a ₹500 order gets 422; two refusals block cash and the owner can lift it; handover of ₹900 against ₹1,000 stores `difference_paise == -10000` and leaves nothing outstanding; the same order cannot be handed over twice; restock returns only the stated quantity.
- [ ] **Step 2:** Run `uv run pytest tests/test_delivery.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `delivery and cash handover`

### Task 10: Refunds and account deletion

**Files:** Modify `backend/app/{refunds,auth}.py`; create `backend/tests/test_refunds.py`

**Interfaces produced:**
- `POST /orders/{number}/refund-request` (photo and reason), `POST /staff/orders/{number}/refund-request {amount_paise, reason}`
- Owner: `GET /refunds`, `POST /refunds/{id}/approve {amount_paise, reference?}`, `POST /refunds/{id}/decline {reason}`
- `reconcile_refunds(db, now) -> int`
- `DELETE /me`

**Rules:** Money received is `paid_paise` or `cash_collected_paise`. Refunds that are `processing` or `paid` can never total more than that, checked with the order row locked. Customers can request within 24 hours of delivery, with a photo. A Razorpay refund is saved as `processing` before calling Razorpay, with our refund id attached. After a timeout, look it up at Razorpay before trying again. Cash refunds need a reference. Account deletion is refused while an order or refund is open; otherwise it clears name, phone, addresses and the address copy on orders, deletes damage photos, and ends sessions.

- [ ] **Step 1:** Write failing tests: a manager approving gets 403; approving twice at the same time calls Razorpay once; ₹300 then ₹300 on a ₹500 order fails the second; a timeout followed by `reconcile_refunds` finds the refund and makes no second call; a request at 24h 1m gets 409; a cash refund without a reference gets 422; deletion with an open order gets 409; after deletion the phone is gone from every table except the audit log, which never had it.
- [ ] **Step 2:** Run `uv run pytest tests/test_refunds.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Register `reconcile_refunds` (5 min).
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `refunds and account deletion`

### Task 11: Owner reports

**Files:** Create `backend/app/reports.py`, `backend/tests/test_reports.py`

**Interfaces produced:**
- `period(kind: "day"|"week"|"month"|"custom", date, end=None) -> tuple[datetime, datetime]`
- `GET /reports/sales?kind=&date=&end=&shop=` and the same with `.csv`

**Definitions:** Orders count by placed time. Sales are delivered orders by delivered time. Average order value is sales ÷ delivered orders. Razorpay money counts by paid time, cash by delivered time, refunds by refunded time. Net is Razorpay + cash − refunds − Razorpay fees. On time means delivered by the end of the slot.

- [ ] **Step 1:** Write failing tests: an order delivered at 00:30 IST on 2 January is in 2 January; the week of Thursday 31 December 2026 starts Monday 28 December; a mixed set of Razorpay, cash, refund and short handover orders produces exact expected totals; an empty period returns zeros, not an error; a plant named `=1+1` is written to CSV as `'=1+1`; a manager and an admin both get 403.
- [ ] **Step 2:** Run `uv run pytest tests/test_reports.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement with SQL aggregates.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Commit: `owner reports`

### Task 12: Admin monitoring

**Files:** Create `backend/app/monitoring.py`, `backend/tests/test_monitoring.py`

**Interfaces produced:**
- Middleware counting requests by route template, flushed every 10 seconds
- `record_system_stats(db, now)`: processor, memory, disk, database size
- `GET /admin/live`, `GET /admin/report?kind=&date=`: requests, average and slowest times, errors, slowest routes, failed payments, failed messages, last backup

**Rules:** Store route templates (`/orders/{number}`), never real URLs or personal data. A monitoring failure never fails a customer request. Error details go to the server log. Per-minute rows are kept for 400 days.

- [ ] **Step 1:** Write failing tests: 3 requests and 1 error give `count == 4, errors == 1` for the route; two orders produce one route row; a failed stats write still returns 200 to the customer; `last_backup_at` older than 2 hours gives `backup_ok == false`; an owner gets 403.
- [ ] **Step 2:** Run `uv run pytest tests/test_monitoring.py -n auto`. Expected: FAIL.
- [ ] **Step 3:** Implement. Register `record_system_stats` (60s) and daily clean-up.
- [ ] **Step 4:** Run the whole suite: `uv run pytest -n auto`. Expected: PASS.
- [ ] **Step 5:** Commit: `admin monitoring`

---

# Part B: Design and customer website

### Task 13: Brand and design system

**Files:** Create `docs/design/{brand.md,comparison.md,review-log.md}`, `web/` (React Router base), `web/app/styles.css`, `web/app/ui/index.tsx`, `web/app/design/{page,home,plant,checkout,tracking,owner,orders}.tsx` (sample pages, development only), `web/e2e/design.spec.ts`

**Interfaces produced:**
- Design tokens in `styles.css`: colours, the 8 type sizes and 8-point spacing from spec section 5A, corner shapes, motion. Later screens use only these.
- `Button {kind: "primary"|"quiet"|"danger", busy?: boolean}`, `Loader`, `Select`, `ToScale {plants}`, `Line {stops, current, selected, label}`, plus `Field`, `Price {paise}`, `ShopFrame`, `StaffFrame`

**Direction to develop: "The Bloom Line".** The name joins *metro* and *bloom*, and the design does too:
- **Centre line:** every page is balanced around one vertical axis, like a flower or a station sign.
- **Replaced after owner feedback:** the drawn petal field and plant drawings are gone. The home page is one huge headline and one group of plants on flat orange. See `docs/design/brand.md`.
- **Metro line:** order tracking is a metro map with one station per step. The same line marks order stages on the manager screen.
- **Colour:** white, near-black and orange. Green comes only from the plants, so they are the brightest thing on the page.

- [ ] **Step 1:** Research at least 12 sites: Indian and foreign plant shops, the best-designed shops outside plants, and at least 4 order or sales dashboards. For each, save a screenshot and one line on what to learn or avoid in `comparison.md`. Learn from them; copy nothing.
- [ ] **Step 2:** Mock up the home page in three clearly different versions of the direction. Score each against the scorecard below, choose one, and record why.
- [ ] **Step 3:** Choose fonts licensed for web use that include `₹`. Not Inter, Roboto, Poppins, Space Grotesk or Outfit.
- [ ] **Step 4:** Write failing Playwright checks for the sample page at 360, 768, 1280 and 1920px: left and right outer margins match within 1px; grids are centred, including a last row that is not full; button labels are centred within 1px; no `linear-gradient` anywhere in the built CSS; every colour comes from a token; every margin, padding, gap and control height is a multiple of 8px (4px only inside components); every font size and line height is a pair from the type scale; each screen has at most one primary button in view; buttons are at least 48px high; axe finds no serious problems.
- [ ] **Step 5:** Run `npx playwright test design`. Expected: FAIL.
- [ ] **Step 6:** Build the tokens and components with every state: normal, hover, pressed, keyboard focus, busy, disabled and error. Motion stops when the visitor has asked for reduced motion.
- [ ] **Step 7:** Run again. Expected: PASS.
- [ ] **Step 8:** Do the design review below on the home, plant, checkout, tracking, owner dashboard and manager orders mock-ups.
- [ ] **Step 9:** Commit: `brand and design system`
- [ ] **Step 10:** **Show the owner** the six mock-ups on phone and desktop, next to the competitors. Build no real pages until they approve.

**Design review, used here and at the end of Tasks 14 to 17**

Take screenshots at all four widths and look at them. Score each line 1 to 5, write every fault in `review-log.md`, fix them and repeat. Do **at least three rounds**. Finish only when every line scores 5 and a round finds nothing new.

| Check | Question |
|---|---|
| Balance | Fold the page down the middle: does it feel even? |
| Hierarchy | Blur the screenshot: is the most important thing still what you see first? |
| Clean | Can anything be removed without losing meaning? |
| Clear | Is the next step obvious within 3 seconds? |
| Ours | With the logo hidden, is it still clearly MetroBloom? |
| Consistent | Do the same things look and behave the same everywhere? |
| Real | Is all text specific and true, with no filler or invented claims? |
| Best | Next to the comparison sites, would you choose this one? |

### Task 14: Website base, home, search and plant pages

**Files:** Create `web/app/lib/{api,money}.ts`; modify `web/app/{root.tsx,routes.ts}`; create `app/shop/{layout,home,category,plant,policy}.tsx` (search is the category page with `?q=`), `app/shop/sitemap.ts`, `web/tests/`, `web/e2e/browse.spec.ts`

**Interfaces produced:**
- `api<T>(path, init?, request?) -> Promise<T>`, throwing `ApiError {status, code, message}`; it passes the visitor's cookie through when rendering on the server
- Types generated from the backend with `openapi-typescript` (`npm run types`)
- `rupees(paise: number) -> string`, so `rupees(149900) === "₹1,499"` and `rupees(149950) === "₹1,499.50"`
- `pincode` cookie, set by the pincode box

- [ ] **Step 1:** Write failing tests: the `rupees` values above; Playwright checks that a plant page's HTML contains its name and price with JavaScript off, an unserved pincode shows "not in your area yet", and axe finds no serious problems on home, category and plant pages at 360px and 1280px.
- [ ] **Step 2:** Run `npm test` and `npx playwright test browse`. Expected: FAIL.
- [ ] **Step 3:** Build the pages from the approved mock-ups and Task 13 components: one large centred plant photo, care icons with text labels. Include page titles, descriptions, Product structured data, sitemap, and pages for not found and server errors.
- [ ] **Step 4:** Run both again. Expected: PASS.
- [ ] **Step 5:** Commit: `shop browsing pages`
- [ ] **Step 6:** Do the design review from Task 13, then **show the owner** the home, category and plant pages on phone and desktop. Apply changes before Task 15.

### Task 15: Cart, checkout and customer account

**Files:** Create `web/app/lib/cart.ts`, `web/app/shop/{cart,login,checkout,order,orders,addresses,account}.tsx`, `web/tests/cart.test.ts`, `web/e2e/checkout.spec.ts`

**Interfaces consumed:** `/quote`, `/orders`, `/payments/verify`, `/slots`, `/addresses`, `/auth/*`

**Rules:** The cart lives in the browser as `{size_id, qty}` only; prices always come from `/quote`. One idempotency key per checkout attempt, kept across retries. The Razorpay window opens with the server's order id. The page shows "paid" only when the server says so, and checks every 3 seconds while waiting. Tracking refreshes every 30 seconds.

- [ ] **Step 1:** Write failing tests: a damaged saved cart becomes an empty cart; Playwright covers a cash order from browse to tracking, a faked successful Razorpay payment, closing the payment window and paying again, a price change shown before payment, a plant that sells out in the cart, a disabled cash option with its reason, cancelling, a refund request with a photo, and keyboard-only checkout; axe on every page.
- [ ] **Step 2:** Run `npm test` and `npx playwright test checkout`. Expected: FAIL.
- [ ] **Step 3:** Build the pages.
- [ ] **Step 4:** Run both again. Expected: PASS.
- [ ] **Step 5:** Do the design review from Task 13 and fix what it finds.
- [ ] **Step 6:** Commit: `cart, checkout, account`

---

# Part C: Staff dashboard and delivery screens

### Task 16: Manager and delivery screens

**Files:** Create `web/app/staff/{layout,login,orders,order,stock,cash,products,product,categories}.tsx`, `web/app/delivery/{layout,list,order}.tsx`, `web/e2e/staff.spec.ts`

**Rules:** New orders are checked every 10 seconds, with a sound and a notice. Browsers block sound until the page is clicked, so show a "Turn on sound" button. Orders from other shops have no action buttons and say which shop owns them. Delivery screens have large buttons, a call link, and a Google Maps link made from the address, which needs no paid Maps key. Staff pages are hidden from search engines.

- [ ] **Step 1:** Write failing Playwright tests: a manager takes an order through confirm, pack and assign; another shop's order shows no action buttons; a rider starts, enters the code and records cash; five wrong codes show "ask your manager"; a manager records a short handover with a note; a manager adds a plant in two categories and sees it in the shop, changes a price, adds a category and moves its home tile; two managers editing one plant get a clear message and lose nothing they typed; losing the connection shows "not saved, try again" and keeps what was typed; axe on every page.
- [ ] **Step 2:** Run `npx playwright test staff`. Expected: FAIL.
- [ ] **Step 3:** Build the screens.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Do the design review from Task 13 and fix what it finds.
- [ ] **Step 6:** Commit: `manager and delivery screens`

### Task 17: Owner and admin screens

**Files:** Create `web/app/staff/{reports,refunds,changes,shops,people,settings,customers}.tsx` (the owner uses the product and category screens from Task 16), `web/app/staff/admin/{live,report}.tsx`, `web/e2e/owner.spec.ts`

**Interfaces consumed:** `/reports/*`, `/refunds`, `/plants`, `/shops`, `/staff`, `/settings`, `/admin/*`, `/staff/cash`, `/customers/blocked`

- [ ] **Step 1:** Write failing Playwright tests: the owner logs in with OTP and authenticator code; adds a plant with a photo and two sizes and sees it in the shop; sees who changed a price and the old value; approves a partial refund; declines one with a reason; switches between day, week and month and downloads the CSV; moves an order to another shop; restores cash for a blocked customer; removes a manager, who is then logged out; an admin sees performance but no sales figures; axe on every page.
- [ ] **Step 2:** Run `npx playwright test owner`. Expected: FAIL.
- [ ] **Step 3:** Build the screens. Read the `dataviz` skill before drawing any chart.
- [ ] **Step 4:** Run again. Expected: PASS.
- [ ] **Step 5:** Do the design review from Task 13 and fix what it finds.
- [ ] **Step 6:** Commit: `owner and admin screens`

---

# Part D: Going live

### Task 18: Server setup, backups and restore

**Files:** Create `deploy/{nginx.conf,metrobloom-api.service,metrobloom-web.service,metrobloom-worker.service,backup.service,backup.timer,deploy.sh,backup.sh,restore-check.sh,README.md}`

**Rules:** Nginx sends `/api` to FastAPI, `/media` to public photos and everything else to the website, with HTTPS from Let's Encrypt. PostgreSQL listens only on the server itself. Services run as a non-root user and restart on failure. `backup.sh` uses `pg_dump -Fc` hourly and photos nightly, sent encrypted by `restic` to storage outside the VPS, kept 30 days; it saves `last_backup_at` only on success. `deploy.sh` backs up, installs, migrates, restarts and checks `/healthz`, returning to the previous version if that fails.

- [ ] **Step 1:** Write the files. Run `shellcheck deploy/*.sh`. Expected: no warnings.
- [ ] **Step 2:** **Needs the owner:** VPS access, backup storage and DNS for metrobloom.in. Set up `staging.metrobloom.in` first, behind a password.
- [ ] **Step 3:** Run `nginx -t` and `deploy.sh` on the server. Expected: `/healthz` returns `{"ok": true}` over HTTPS.
- [ ] **Step 4:** Run `restore-check.sh`, which restores the latest backup into an empty database and compares row counts for `orders`, `refunds` and `users`. Expected: `restore ok`.
- [ ] **Step 5:** Stop each service once. Expected: it restarts within 10 seconds. Set up the outside uptime check on `/healthz`.
- [ ] **Step 6:** Commit: `deployment, backups, restore check`

### Task 19: Final check on staging

**Files:** Create `docs/launch-checklist.md`

- [ ] **Step 1:** Run every backend and web test. Expected: PASS.
- [ ] **Step 2:** On staging, place one real Razorpay **test-mode** order and one cash order, and take both to delivered. Refund the Razorpay one. Compare the owner report with a hand calculation. Expected: exact match.
- [ ] **Step 3:** Load check for one minute: 50 visitors browsing and 10 checking out. Expected: no errors, 95% of pages under 1 second, stock never negative.
- [ ] **Step 4:** Check each item in spec section 12 and record the evidence in `docs/launch-checklist.md`.
- [ ] **Step 5:** List what only the owner can finish: live Razorpay keys, DLT and WhatsApp template approval, policy text, CA advice on GST, real plants and photos.
- [ ] **Step 6:** Commit: `launch checklist`
