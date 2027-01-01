import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.audit import audit


def test_health_checks_database(client):
    assert client.get("/healthz").json() == {"ok": True}


def test_stock_cannot_go_negative(db, make_shop, make_size):
    size = make_size(stock={make_shop(): 0})
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE stock SET available = -1 WHERE size_id = :s"), {"s": size.id})


@pytest.mark.parametrize("sql", ["DELETE FROM audit_log", "UPDATE audit_log SET action = 'x'"])
def test_audit_log_cannot_be_changed(db, sql):
    audit(db, None, "test", "order", 1)
    db.flush()
    with pytest.raises(DBAPIError):
        db.execute(text(sql))
