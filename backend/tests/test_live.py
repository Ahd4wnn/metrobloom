import threading
import time

import pytest
from conftest import API

from app import live


@pytest.fixture
def hear(world, monkeypatch):
    """hear(client, work) keeps a live connection open while `work` runs, and counts what it was told."""
    monkeypatch.setattr(live, "LASTS", 1.5)

    def run(client, work):
        got = []
        t = threading.Thread(target=lambda: got.append(client.get(f"{API}/live")))
        t.start()
        time.sleep(0.7)  # past the first "changed", which is sent when the listener starts
        before = len(live.pages)
        work()
        t.join(10)
        assert (before, len(live.pages), got[0].status_code) == (1, 0, 200)
        return got[0].text

    run(world.owner, lambda: None)  # the listener has started
    return lambda client, work: run(client, work).count("data: changed")


def test_the_shop_the_owner_and_the_customer_hear_of_an_order_at_once(world, hear):
    assert hear(world.manager, world.order) == 1
    assert hear(world.owner, world.order) == 1
    n = world.order()
    assert hear(world.customer, lambda: world.staff(n, "confirm")) == 1


def test_customers_and_delivery_people_hear_only_about_their_own(world, hear, login):
    n = world.order()
    assert hear(login("customer"), lambda: world.staff(n, "confirm")) == 0
    assert hear(world.rider, lambda: world.staff(n, "pack")) == 0
    assert hear(world.rider, lambda: world.staff(n, "assign", rider_id=world.rider.user.id)) == 1


def test_a_live_connection_says_nothing_private(world, monkeypatch):
    monkeypatch.setattr(live, "LASTS", 0.2)
    world.order()
    r = world.customer.get(f"{API}/live")
    assert set(r.text.split("\n")) <= {"data: open", "data: changed", ":", ""} and r.headers["x-accel-buffering"] == "no"


def test_only_people_who_are_logged_in_connect(client):
    assert client.get(f"{API}/live").status_code == 401
