from datetime import timedelta

import pytest
from conftest import API, new_client

from app import clock, monitoring
from app import models as m


@pytest.fixture(autouse=True)
def fresh():
    monitoring._seen.clear()


@pytest.fixture
def crash():
    from fastapi.testclient import TestClient

    from app.main import app

    @app.get("/crash/{n}")
    def boom(n: int):
        if n:
            raise RuntimeError
        return {}

    yield lambda n: TestClient(app, base_url="https://testserver", raise_server_exceptions=False).get(f"/crash/{n}")
    app.router.routes.pop()


def test_counts_and_errors(db, crash):
    assert [crash(n).status_code for n in (0, 0, 0, 7)] == [200, 200, 200, 500]
    monitoring.flush()
    assert [(r.route, r.count, r.errors) for r in db.query(m.RequestStat)] == [("GET /crash/{n}", 4, 1)]
    crash(0)
    monitoring.flush()
    db.expire_all()
    assert sum(r.count for r in db.query(m.RequestStat)) == 5


def test_real_addresses_are_never_kept(db, world):
    monitoring._seen.clear()
    for n in ("MB-000001", "MB-000002"):
        world.customer.get(f"{API}/orders/{n}")
    new_client().get("/9845012345")
    monitoring.flush()
    assert sorted(r.route for r in db.query(m.RequestStat)) == ["GET /orders/{number}", "GET unknown page"]


def test_monitoring_trouble_never_reaches_a_customer(client, monkeypatch):
    monkeypatch.setattr(monitoring, "engine", None)
    assert client.get("/healthz").status_code == 200
    monitoring.flush()
    assert client.get("/healthz").status_code == 200


def test_live_and_report(db, login):
    admin = login("admin")
    monitoring.record_system_stats(db, clock.now())
    db.merge(m.Setting(key="last_backup_at", value=(clock.now() - timedelta(hours=3)).isoformat()))
    db.commit()
    admin.get("/healthz")
    monitoring.flush()
    live = admin.get(f"{API}/admin/live").json()
    assert live["count"] >= 1 and live["backup_ok"] is False and live["system"]["db_bytes"] > 0 and len(live["minutes"]) == 60
    assert admin.get(f"{API}/admin/report?kind=week").json()["count"] >= 1
    assert "sales" not in str(live)
    assert login("owner").get(f"{API}/admin/live").status_code == 403


def test_tidy_removes_old_phone_numbers(db, make_user):
    old = clock.now() - timedelta(days=100)
    db.add_all([m.OtpChallenge(phone="+919845012345", code_hash="x", ip="x", created_at=old, expires_at=old), m.Message(phone="+919845012345", template="x", params={}, status="sent", next_try_at=old, created_at=old), m.LoginSession(token_hash="x", user_id=make_user().id, mfa_ok=True, expires_at=old)])
    db.commit()
    monitoring.tidy(db, clock.now())
    db.commit()
    assert [db.query(t).count() for t in (m.OtpChallenge, m.Message, m.LoginSession)] == [0, 0, 0]
