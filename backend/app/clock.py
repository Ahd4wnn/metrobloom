from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now() -> datetime:
    """The only place that reads the time, so tests can move it."""
    return datetime.now(UTC)


def ist(day: date, at: time = time()) -> datetime:
    return datetime.combine(day, at, IST)


def today() -> date:
    return now().astimezone(IST).date()


__all__ = ["IST", "ist", "now", "timedelta", "today"]
