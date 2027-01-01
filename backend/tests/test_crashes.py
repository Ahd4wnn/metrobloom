import pytest
from conftest import API, code, new_client
from sqlalchemy.exc import IntegrityError

from app import clock, crashes, worker
from app import models as m


@pytest.fixture(autouse=True)
def fresh():
    crashes._minute[:] = [None, 0]


@pytest.fixture
def broken():
    from fastapi.testclient import TestClient

    from app.main import app

    @app.get("/broken/{n}")
    def broken(n: int):
        raise ValueError(f"no plant {n} for 9845012345 or a@b.in")

    yield lambda n: TestClient(app, base_url="https://testserver", raise_server_exceptions=False).get(f"/broken/{n}?token=secret")
    app.router.routes.pop()


def test_the_same_crash_is_one_report_without_personal_details(db, login, broken):
    assert [broken(n).status_code for n in (1, 2, 3)] == [500, 500, 500]
    [c] = login("admin").get(f"{API}/admin/crashes").json()
    assert (c["source"], c["title"], c["place"], c["count"]) == ("server", "ValueError: no plant 1 for [number] or [email]", "GET /broken/{n}", 3)
    assert c["detail"].startswith("broken (") and "test_crashes.py:" in c["detail"]
    assert "secret" not in str(c) and "9845" not in str(c)


def test_a_fixed_crash_opens_again_when_it_comes_back(login, broken):
    admin = login("admin")
    broken(1)
    [c] = admin.get(f"{API}/admin/crashes").json()
    assert admin.get(f"{API}/admin/live").json()["open_crashes"] == 1
    assert admin.post(f"{API}/admin/crashes/{c['id']}/fixed").status_code == 200
    seen = lambda fixed: [x["count"] for x in admin.get(f"{API}/admin/crashes", params={"fixed": fixed}).json()]
    assert (seen(False), seen(True)) == ([], [1])
    broken(1)
    assert (seen(False), seen(True)) == ([2], [])


def test_only_the_admin_sees_crashes(world):
    for who in (new_client(), world.customer, world.rider, world.manager, world.owner):
        assert who.get(f"{API}/admin/crashes").status_code in (401, 403)
        assert who.post(f"{API}/admin/crashes/1/fixed").status_code in (401, 403)


def test_the_website_and_apps_can_report(db, login):
    body = {"source": "browser", "title": "TypeError: x is undefined\0", "place": "/orders/MB-000001?code=1234", "detail": "at buy (https://metrobloom.in/a.js?v=1:2:3)"}
    assert new_client().post(f"{API}/crashes", json=body, headers={"User-Agent": "Android phone"}).status_code == 202
    [c] = login("admin").get(f"{API}/admin/crashes").json()
    assert (c["title"], c["place"], c["device"]) == ("TypeError: x is undefined", "/orders/MB-000001", "Android phone")
    assert new_client().post(f"{API}/crashes", json=body | {"source": "server"}).status_code == 422  # only our own server may say that
    assert new_client().post(f"{API}/crashes", json=body | {"detail": "x" * 20001}).status_code == 422


def test_nobody_can_fill_the_disk(db, monkeypatch):
    monkeypatch.setattr(crashes, "MOST", 2)
    monkeypatch.setattr(crashes, "PER_MINUTE", 5)
    send = lambda t: new_client().post(f"{API}/crashes", json={"source": "browser", "title": t})
    assert [send(t).status_code for t in "aabcb"] == [202] * 5
    assert sorted((c.title, c.count) for c in db.query(m.Crash)) == [("a", 2), ("b", 2)]
    assert code(send("a")) == "too_many"


def test_a_broken_job_is_reported_and_database_words_stay_out(db):
    orig, params = Exception("duplicate key\nDETAIL: Key (name)=(Ananya)"), {"phone": "+919845012345"}

    def generate_things(*_):
        try:
            raise KeyError("slot")
        except KeyError as e:
            raise IntegrityError("INSERT ...", params, orig) from e

    worker.run_due([(60, generate_things)], {}, 1.0)
    c = db.query(m.Crash).one()
    assert (c.source, c.place, c.title) == ("job", "generate_things", "IntegrityError: duplicate key")
    assert "Before that" in c.detail and "Ananya" not in c.detail and "+91" not in c.detail


def test_trouble_while_saving_a_crash_never_makes_it_worse(broken, monkeypatch):
    monkeypatch.setattr(crashes, "SessionLocal", None)
    assert broken(1).json()["detail"]["code"] == "server_error"


def test_old_crashes_are_removed(db):
    from datetime import timedelta

    from app import monitoring

    crashes.save("browser", "old", "", "")
    monitoring.tidy(db, clock.now() + timedelta(days=91))
    db.commit()
    assert db.query(m.Crash).count() == 0
