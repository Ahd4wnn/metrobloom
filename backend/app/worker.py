"""Runs the background jobs: python -m app.worker"""

import logging
import time
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from . import clock
from .alerts import push_waiting
from .crashes import record
from .db import SessionLocal
from .messages import send_due_messages
from .monitoring import record_system_stats, tidy
from .orders import alert_unconfirmed
from .payments import expire_unpaid
from .refunds import reconcile_refunds
from .shops import generate_slots

log = logging.getLogger("metrobloom")
Job = Callable[[Session, datetime], object]
JOBS: list[tuple[int, Job]] = [(5, send_due_messages), (1, push_waiting), (30, expire_unpaid), (60, alert_unconfirmed), (300, reconcile_refunds), (60, record_system_stats), (3600, generate_slots), (86400, tidy)]


def run_due(jobs: list[tuple[int, Job]], next_at: dict[str, float], tick: float) -> None:
    for every, job in jobs:
        if next_at.get(job.__name__, 0) > tick:
            continue
        next_at[job.__name__] = tick + every
        try:
            with SessionLocal() as db:
                job(db, clock.now())
                db.commit()
        except Exception as e:  # one broken job must never stop the others
            log.exception("job %s failed", job.__name__)
            record("job", e, job.__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    next_at: dict[str, float] = {}
    while True:
        run_due(JOBS, next_at, time.monotonic())
        time.sleep(1)


if __name__ == "__main__":
    main()
