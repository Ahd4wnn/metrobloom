import logging
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta

import psutil
from fastapi import APIRouter, Request
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import clock
from .config import settings
from .db import DB, engine
from .models import Crash, LoginSession, Message, Order, OtpChallenge, RazorpayEvent, RequestStat, Setting, SystemStat
from .reports import Kind, period
from .security import Admin

router = APIRouter(prefix="/admin")
log = logging.getLogger("metrobloom")
_seen: dict[tuple[datetime, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])  # count, errors, total ms, slowest ms
_lock = threading.Lock()


async def count_requests(request: Request, call_next):
    began, failed = time.perf_counter(), True
    try:
        response = await call_next(request)
        failed = response.status_code >= 500
        return response
    finally:
        ms = round((time.perf_counter() - began) * 1000)
        # The pattern, such as /orders/{number}, and never the real address: that could hold personal details.
        route = f"{request.method} {getattr(request.scope.get('route'), 'path', 'unknown page')}"
        with _lock:
            row = _seen[clock.now().replace(second=0, microsecond=0), route]
            row[0] += 1
            row[1] += failed
            row[2] += ms
            row[3] = max(row[3], ms)


def flush() -> None:
    with _lock:
        rows = [{"minute": m, "route": r, "count": c, "errors": e, "total_ms": t, "max_ms": x} for (m, r), (c, e, t, x) in _seen.items()]
        _seen.clear()
    if not rows:
        return
    q = insert(RequestStat).values(rows)
    add = {k: getattr(RequestStat, k) + getattr(q.excluded, k) for k in ("count", "errors", "total_ms")}
    try:
        with engine.begin() as c:
            c.execute(q.on_conflict_do_update(index_elements=["minute", "route"], set_=add | {"max_ms": func.greatest(RequestStat.max_ms, q.excluded.max_ms)}))
    except Exception as e:  # losing ten seconds of numbers is fine; failing a customer is not
        log.error("request numbers were not saved: %s", type(e).__name__)


def keep_flushing(stop: threading.Event) -> None:
    while not stop.wait(10):
        flush()


def record_system_stats(db: Session, now: datetime) -> None:
    size = db.scalar(text("SELECT pg_database_size(current_database())"))
    row = {"minute": now.replace(second=0, microsecond=0), "cpu": round(psutil.cpu_percent(0.2)), "memory": round(psutil.virtual_memory().percent), "disk": round(psutil.disk_usage(str(settings.media_dir)).percent), "db_bytes": size}
    db.execute(insert(SystemStat).values(row).on_conflict_do_nothing())


def tidy(db: Session, now: datetime) -> None:
    """Removes what is no longer needed, starting with anything that holds a phone number."""
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now))
    db.execute(delete(OtpChallenge).where(OtpChallenge.created_at < now - timedelta(days=1)))
    db.execute(delete(Message).where(Message.status != "queued", Message.created_at < now - timedelta(days=90)))
    db.execute(delete(RazorpayEvent).where(RazorpayEvent.at < now - timedelta(days=90)))
    db.execute(delete(Crash).where(Crash.last_at < now - timedelta(days=90)))
    for table in (RequestStat, SystemStat):
        db.execute(delete(table).where(table.minute < now - timedelta(days=400)))


def numbers(db: Session, a: datetime, b: datetime) -> dict:
    where = (RequestStat.minute >= a, RequestStat.minute < b)
    count, errors, total, slowest = db.execute(select(func.coalesce(func.sum(RequestStat.count), 0), func.coalesce(func.sum(RequestStat.errors), 0), func.coalesce(func.sum(RequestStat.total_ms), 0), func.coalesce(func.max(RequestStat.max_ms), 0)).where(*where)).one()
    avg = func.sum(RequestStat.total_ms) / func.sum(RequestStat.count)
    routes = db.execute(select(RequestStat.route, func.sum(RequestStat.count), avg, func.max(RequestStat.max_ms), func.sum(RequestStat.errors)).where(*where).group_by(RequestStat.route).order_by(avg.desc()).limit(15)).all()
    backup = db.get(Setting, "last_backup_at")
    at = datetime.fromisoformat(backup.value) if backup else None
    n = lambda *w: db.scalar(select(func.count()).where(*w))
    return {
        "from": a, "to": b, "count": int(count), "errors": int(errors), "average_ms": round(total / count) if count else 0, "slowest_ms": slowest,
        "routes": [{"route": r, "count": int(c), "average_ms": round(m), "slowest_ms": x, "errors": int(e)} for r, c, m, x, e in routes],
        "unpaid_orders": n(Order.status == "cancelled", Order.reason == "unpaid", Order.closed_at >= a, Order.closed_at < b),
        "failed_messages": n(Message.status == "failed", Message.created_at >= a, Message.created_at < b), "waiting_messages": n(Message.status == "queued"),
        "new_crashes": n(Crash.first_at >= a, Crash.first_at < b), "last_backup_at": at, "backup_ok": bool(at and clock.now() - at < timedelta(hours=2)),
    }  # fmt: skip


@router.get("/live")
def live(user: Admin, db: DB):
    now = clock.now()
    a = now.replace(second=0, microsecond=0) - timedelta(minutes=59)
    per_minute = dict(db.execute(select(RequestStat.minute, func.sum(RequestStat.count)).where(RequestStat.minute >= a).group_by(RequestStat.minute)).all())
    system = db.scalar(select(SystemStat).order_by(SystemStat.minute.desc()).limit(1))
    return numbers(db, a, now + timedelta(minutes=1)) | {
        "open_crashes": db.scalar(select(func.count()).where(Crash.fixed_at.is_(None))),
        "minutes": [{"at": m, "count": int(per_minute.get(m, 0))} for m in (a + timedelta(minutes=n) for n in range(60))],
        "system": {k: getattr(system, k) for k in ("minute", "cpu", "memory", "disk", "db_bytes")} if system else None,
    }


@router.get("/report")
def report(user: Admin, db: DB, kind: Kind = "day", date: date | None = None, end: date | None = None):
    a, b = period(kind, date or clock.today(), end)
    avg = lambda c: func.coalesce(func.round(func.avg(c)), 0)
    cpu, memory, disk = db.execute(select(avg(SystemStat.cpu), avg(SystemStat.memory), func.coalesce(func.max(SystemStat.disk), 0)).where(SystemStat.minute >= a, SystemStat.minute < b)).one()
    return numbers(db, a, b) | {"system": {"cpu": int(cpu), "memory": int(memory), "disk": int(disk)}}

