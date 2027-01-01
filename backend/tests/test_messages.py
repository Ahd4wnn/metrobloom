from datetime import timedelta

import pytest

from app import clock, messages, worker
from app import models as m


@pytest.fixture
def queued(db):
    messages.enqueue(db, "+919845012345", "order_refunded", {"number": "MB-000001", "amount": "₹500"}, None)
    db.commit()
    return db.query(m.Message).one()


def test_failure_waits_a_minute_then_gives_up_after_five(db, queued, monkeypatch):
    def broken(_):
        raise RuntimeError

    monkeypatch.setattr(messages, "deliver", broken)
    now, waits = clock.now(), []
    for _ in range(5):
        messages.send_due_messages(db, now)
        waits.append((queued.next_try_at - now) // timedelta(minutes=1))
        assert messages.send_due_messages(db, now) == 0 and queued.attempts == len(waits)  # not again until it is due
        now = max(now, queued.next_try_at)
    assert waits[:4] == [1, 5, 30, 120]
    assert (queued.status, queued.attempts) == ("failed", 5)


def test_sent_once(db, queued, monkeypatch):
    sent = []
    monkeypatch.setattr(messages, "deliver", sent.append)
    assert [messages.send_due_messages(db, clock.now()) for _ in range(2)] == [1, 0]
    assert len(sent) == 1


def test_a_change_that_fails_sends_nothing(db):
    messages.enqueue(db, "+919845012345", "delivery_failed", {"number": "MB-000001"}, None)
    db.rollback()
    assert db.query(m.Message).count() == 0


def test_every_template_has_its_words():
    for text, names in messages.TEMPLATES.values():
        assert text.format(**dict.fromkeys(names, "x"))


def test_one_broken_job_does_not_stop_the_next():
    ran = []

    def bad(db, now):
        raise RuntimeError

    worker.run_due([(5, bad), (5, lambda db, now: ran.append(1))], next_at := {}, 100.0)
    worker.run_due([(5, bad), (5, lambda db, now: ran.append(1))], next_at, 101.0)
    assert ran == [1]
