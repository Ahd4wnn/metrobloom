"""Crash reports: the same crash is kept once, with a count, so a thousand failures read as one line."""

import hashlib
import logging
import re
import traceback
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError

from . import clock
from .db import DB, SessionLocal
from .errors import ApiError, not_found
from .fields import words
from .models import Crash
from .security import Admin

router = APIRouter()
log = logging.getLogger("metrobloom")
Source = Literal["server", "job", "website", "browser", "android", "ios"]
HERE = str(Path(__file__).parents[1])
MOST = 1000  # different crashes kept at once, so nobody can fill the disk through the open address below
PER_MINUTE = 120  # ponytail: counted in each server process; move it to Nginx if that is ever too loose
_minute: list = [None, 0]


def clean(s: str) -> str:
    """Phone numbers, codes and keys never belong in a crash report. Neither do NULs, which PostgreSQL refuses."""
    s = s.replace("\0", "")
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", s)
    s = re.sub(r"(https?://[^\s?#)]+)[?#][^\s)]*", r"\1", s)
    return re.sub(r"(?<![\w-])\+?\d[\d ]{4,}\d", "[number]", s)


def save(source: Source, title: str, place: str, detail: str, device: str = "") -> None:
    title, place, detail, device = clean(title.strip())[:300] or "Unknown", clean(place.split("?")[0])[:200], clean(detail)[:8000], clean(device)[:300]
    top = detail.strip().split("\n")[0]
    same = hashlib.sha256(re.sub(r"\d+", "#", f"{source}|{title}|{top}").encode()).hexdigest()
    now = clock.now()
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Crash)) >= MOST and not db.scalar(select(Crash.id).where(Crash.same == same)):
            return
        q = insert(Crash).values(same=same, source=source, title=title, place=place, detail=detail, device=device, count=1, first_at=now, last_at=now)
        # A crash that comes back after it was marked as fixed opens again.
        q = q.on_conflict_do_update(index_elements=["same"], set_={"count": Crash.count + 1, "last_at": now, "place": place, "detail": detail, "device": device, "fixed_at": None})
        db.execute(q)
        db.commit()


def record(source: Source, e: BaseException, place: str) -> None:
    """Keeps an error of our own. It must never cause a second one."""
    try:
        # The database's own words can hold a customer's details after the first line.
        first = str(e.orig if isinstance(e, DBAPIError) else e).split("\n")[0]
        parts, cause = [], e
        while cause and len(parts) < 5:
            # The newest call first, and only code: the values are left out.
            parts.append("\n".join(f"{f.name} ({f.filename.removeprefix(HERE)}:{f.lineno})  {f.line}" for f in reversed(traceback.extract_tb(cause.__traceback__))))
            cause = cause.__cause__ or (None if cause.__suppress_context__ else cause.__context__)
        save(source, f"{type(e).__name__}: {first}", place, "\n\nBefore that:\n".join(parts))
    except Exception as again:
        log.error("a crash was not saved: %s", type(again).__name__)


class Report(BaseModel):
    source: Literal["website", "browser", "android", "ios"]
    title: words(2000)
    place: words(2000, 0) = ""
    detail: words(20000, 0) = ""


@router.post("/crashes", status_code=202)
def report(body: Report, request: Request):
    """The website and the apps report their own crashes here, also for people who are not logged in."""
    minute = clock.now().replace(second=0, microsecond=0)
    if _minute[0] != minute:
        _minute[:] = [minute, 0]
    _minute[1] += 1
    if _minute[1] > PER_MINUTE:
        raise ApiError(429, "too_many", "Too many reports.")
    save(body.source, body.title, body.place, body.detail, request.headers.get("user-agent", ""))
    return {"ok": True}


def view(c: Crash) -> dict:
    return {k: getattr(c, k) for k in ("id", "source", "title", "place", "detail", "device", "count", "first_at", "last_at", "fixed_at")}


@router.get("/admin/crashes")
def crashes(user: Admin, db: DB, fixed: bool = False):
    return [view(c) for c in db.scalars(select(Crash).where(Crash.fixed_at.is_not(None) if fixed else Crash.fixed_at.is_(None)).order_by(Crash.last_at.desc()).limit(100))]


@router.post("/admin/crashes/{crash_id}/fixed")
def mark_fixed(crash_id: int, user: Admin, db: DB):
    c = db.get(Crash, crash_id)
    if not c:
        raise not_found("That crash")
    c.fixed_at = clock.now()
    return view(c)
