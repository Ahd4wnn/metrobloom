"""Tells open pages the moment an order or a refund changes, so they ask for the new state.

The database announces every change itself when it is saved (migration 0003), whichever part of the program made it.
A page is told only that something changed, never what, so nothing private travels here.
"""

import asyncio
import json
import logging
import threading
import time

import psycopg
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from .config import settings
from .models import User
from .security import Anyone

router = APIRouter()
log = logging.getLogger("metrobloom")
LASTS = 300  # seconds, then the browser connects again and its login is checked again
GAP = 0.5  # seconds at least between two pieces of news, so a busy shop does not reload its pages all the time
QUIET = 20  # seconds, then an empty line keeps the connection open


class Page:
    def __init__(self, user: User):
        self.user_id, self.sees_all = user.id, user.role in ("owner", "manager", "admin")
        self.loop, self.news = asyncio.get_running_loop(), asyncio.Event()


pages: set[Page] = set()
_starting, _started = threading.Lock(), threading.Event()


def tell(people: list[int | None] | None) -> None:
    """`people` are the customer and delivery people of the order. None tells everyone."""
    for p in tuple(pages):
        if people is None or p.sees_all or p.user_id in people:
            p.loop.call_soon_threadsafe(p.news.set)


def listen() -> None:
    while True:
        try:
            with psycopg.connect(settings.database_url.replace("+psycopg", ""), autocommit=True) as c:
                c.execute("LISTEN live")
                tell(None)  # something may have changed while nobody listened
                for n in c.notifies():
                    tell(json.loads(n.payload))
        except Exception as e:  # the pages also ask by themselves now and then, so a short gap is safe
            log.error("live: %s", type(e).__name__)
        time.sleep(1)


def start() -> None:
    with _starting:
        if not _started.is_set():
            threading.Thread(target=listen, daemon=True).start()
            _started.set()


async def news(page: Page):
    pages.add(page)
    try:
        until = page.loop.time() + LASTS
        yield "data: open\n\n"
        while (left := until - page.loop.time()) > 0:
            try:
                await asyncio.wait_for(page.news.wait(), min(QUIET, left))
            except TimeoutError:
                yield ":\n\n"
                continue
            page.news.clear()
            yield "data: changed\n\n"
            await asyncio.sleep(GAP)
    finally:
        pages.discard(page)


@router.get("/live")
async def live(user: Anyone):
    start()
    return StreamingResponse(
        news(Page(user)), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    )
