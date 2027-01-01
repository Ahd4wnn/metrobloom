import io

import pytest
from conftest import API, code, together
from PIL import Image

from app import models as m
from app import photos

PLANT = {"name": "Lemon tree", "light": "full_sun", "water": "twice_week", "difficulty": "easy", "category_ids": [], "sizes": [{"label": "Young", "height_cm": 45, "price_paise": 44900}, {"label": "Large", "height_cm": 160, "price_paise": 159900}]}


def picture(size=(800, 1000), kind="JPEG", **k):
    f = io.BytesIO()
    Image.new("RGB", size, "green").save(f, kind, **k)
    return {"photo": ("p.jpg", f.getvalue(), "image/jpeg")}


def live_plant(c, **k):
    """Added, given a photo and shown to customers."""
    p = c.post(f"{API}/plants", json=PLANT | k).json()
    p = c.post(f"{API}/plants/{p['id']}/photos", files=picture()).json()
    r = c.put(f"{API}/plants/{p['id']}", json=form(p) | {"active": True})
    assert r.status_code == 200, r.text
    return r.json()


def form(p):
    return {k: p[k] for k in ("version", "name", "fact", "arrives", "description", "light", "water", "difficulty", "pet_safe", "places", "tax_rate_bp", "photos", "active")} | {"category_ids": [c["id"] for c in p["categories"]], "sizes": [{k: s[k] for k in ("id", "label", "height_cm", "price_paise", "active")} for s in p["sizes"]]}


@pytest.fixture
def manager(login, make_shop):
    return login("manager", make_shop())


@pytest.mark.parametrize("q", ["100%", "_", "\\"])
def test_search_takes_signs_as_plain_text(client, make_size, q):
    make_size(name="Rubber plant")
    make_size(name=f"Fern {q}", slug="fern")
    assert [p["slug"] for p in client.get(f"{API}/plants", params={"q": q}).json()["plants"]] == ["fern"]


def test_hidden_plants_are_hidden(client, make_size):
    make_size(active=False, slug="secret")
    assert client.get(f"{API}/plants").json()["total"] == 0
    assert client.get(f"{API}/plants/secret").status_code == 404


def test_stock_shows_only_for_a_served_pincode(client, make_shop, make_size):
    make_size(stock={make_shop(): 3})
    seen = lambda q: client.get(f"{API}/plants{q}").json()["plants"][0]["sizes"][0]["available"]
    assert (seen(""), seen("?pincode=560001"), seen("?pincode=682001")) == (None, 3, None)


def test_needs_filter(client, make_size):
    make_size(slug="tough", water="rare", light="low")
    make_size(slug="sunny", light="full_sun", difficulty="hard", price=90000)
    find = lambda n: [p["slug"] for p in client.get(f"{API}/plants?need={n}").json()["plants"]]
    assert find("dry") == find("shade") == find("first") == ["tough"]
    assert find("nonsense") == []


def test_where_it_will_live(client, make_size):
    make_size(slug="tree", places=["terrace", "garden"])
    make_size(slug="pot", places=["balcony"])
    assert [p["slug"] for p in client.get(f"{API}/plants?place=garden").json()["plants"]] == ["tree"]


def test_manager_adds_a_plant_customers_can_see(client, manager):
    cat = manager.post(f"{API}/categories", json={"name": "Fruit trees"}).json()
    p = live_plant(manager, category_ids=[cat["id"]])
    assert code(manager.put(f"{API}/categories/{cat['id']}", json={"version": 9, "name": "Fruit trees", "visible": True})) == "changed_elsewhere"
    assert manager.put(f"{API}/categories/{cat['id']}", json={"version": 1, "name": "Fruit trees", "visible": True}).status_code == 200
    seen = client.get(f"{API}/plants?category=fruit-trees").json()["plants"][0]
    assert seen["slug"] == "lemon-tree" and [s["price_paise"] for s in seen["sizes"]] == [44900, 159900]
    assert "version" not in seen and p["version"] == 3


def test_a_plant_without_a_photo_stays_hidden(manager):
    p = manager.post(f"{API}/plants", json=PLANT).json()
    assert p["active"] is False
    assert code(manager.put(f"{API}/plants/{p['id']}", json=form(p) | {"active": True})) == "needs_photo"


def test_old_version_changes_nothing(manager, login, make_shop, client):
    p, other = live_plant(manager), login("manager", make_shop([]))
    assert other.put(f"{API}/plants/{p['id']}", json=form(p) | {"fact": "First"}).status_code == 200
    r = manager.put(f"{API}/plants/{p['id']}", json=form(p) | {"fact": "Second"})
    assert (r.status_code, code(r)) == (409, "changed_elsewhere")
    assert client.get(f"{API}/plants/lemon-tree").json()["fact"] == "First"


def test_two_edits_at_once_one_wins(manager):
    p = live_plant(manager)
    save = lambda fact: lambda: manager.put(f"{API}/plants/{p['id']}", json=form(p) | {"fact": fact}).status_code
    assert sorted(together(save("A"), save("B"))) == [200, 409]


@pytest.mark.parametrize("role", ["rider", "customer", "admin"])
def test_others_cannot_edit(login, make_shop, make_size, role):
    shop, size = make_shop(), make_size()
    c = login(role, shop if role == "rider" else None)
    for verb, path, body in [("post", "/plants", PLANT), ("put", f"/plants/{size.plant_id}", PLANT), ("post", "/categories", {"name": "X"}), ("put", f"/shops/{shop.id}/stock/{size.id}", {"available": 1, "expected": 0}), ("get", "/staff/plants", None), ("get", "/staff/categories", None), ("get", "/catalog/changes", None)]:
        assert c.request(verb, API + path, json=body).status_code == 403, path


def test_stock_rules(login, make_shop, make_size, db):
    a, b = make_shop(), make_shop([])
    size = make_size(stock={a: 5})
    put = lambda c, shop, n, was: c.put(f"{API}/shops/{shop.id}/stock/{size.id}", json={"available": n, "expected": was})
    manager = login("manager", a)
    assert code(put(manager, b, 9, 0)) == "other_shop"
    assert (r := put(manager, a, 9, 4)).status_code == 409 and r.json()["detail"]["available"] == 5
    assert put(manager, a, 9, 5).json() == {"available": 9}
    assert put(login("owner"), b, 2, 0).status_code == 200
    assert db.query(m.AuditLog).filter_by(action="stock_changed").order_by(m.AuditLog.id).first().detail["available"] == [5, 9]


def test_price_change_is_logged_for_the_owner(manager, login):
    p = live_plant(manager)
    new = form(p)
    new["sizes"][0]["price_paise"] = 49900
    assert manager.put(f"{API}/plants/{p['id']}", json=new).status_code == 200
    top = login("owner").get(f"{API}/catalog/changes").json()["changes"][0]
    assert top["who"] == "Manager" and top["detail"]["changes"]["sizes"] == [{"size": "Young", "price_paise": [44900, 49900]}]


def test_names_are_unique_whatever_the_case(manager):
    assert manager.post(f"{API}/categories", json={"name": "Fruit trees"}).status_code == 201
    assert code(manager.post(f"{API}/categories", json={"name": "Fruit Trees"})) == "name_taken"
    manager.post(f"{API}/plants", json=PLANT)
    assert code(manager.post(f"{API}/plants", json=PLANT | {"name": "LEMON TREE"})) == "name_taken"


def test_home_tiles_swap_and_never_double(manager):
    ids = [manager.post(f"{API}/categories", json={"name": n}).json()["id"] for n in ("One", "Two")]
    assert code(manager.put(f"{API}/categories/{ids[0]}", json={"version": 1, "name": "One", "visible": True})) == "category_empty"
    live_plant(manager, category_ids=ids)
    for n, i in enumerate(ids):
        manager.post(f"{API}/categories/{i}/photo", files=picture())
        assert manager.put(f"{API}/categories/{i}", json={"version": 2, "name": ["One", "Two"][n], "visible": True, "home_tile": n + 1}).status_code == 200
    assert manager.put(f"{API}/categories/{ids[1]}", json={"version": 3, "name": "Two", "visible": True, "home_tile": 1}).status_code == 200
    assert [(c["name"], c["home_tile"]) for c in manager.get(f"{API}/categories").json()] == [("Two", 1), ("One", 2)]


def test_a_category_disappears_with_its_last_plant(client, manager):
    cat = manager.post(f"{API}/categories", json={"name": "Herbs"}).json()
    p = live_plant(manager, category_ids=[cat["id"]])
    manager.put(f"{API}/categories/{cat['id']}", json={"version": 1, "name": "Herbs", "visible": True})
    assert len(client.get(f"{API}/categories").json()) == 1
    manager.put(f"{API}/plants/{p['id']}", json=form(p) | {"active": False})
    assert client.get(f"{API}/categories").json() == []


def test_only_real_photos(manager):
    p = manager.post(f"{API}/plants", json=PLANT).json()
    send = lambda data: manager.post(f"{API}/plants/{p['id']}/photos", files={"photo": ("a.jpg", data, "image/jpeg")})
    assert code(send(b"not a photo")) == "bad_photo"
    assert code(send(b"x" * (10 * 1024 * 1024 + 1))) == "photo_too_big"
    gif = io.BytesIO()
    Image.new("RGB", (50, 50)).save(gif, "GIF")
    assert code(send(gif.getvalue())) == "bad_photo"


def test_photo_loses_its_location(manager):
    p = manager.post(f"{API}/plants", json=PLANT).json()
    exif = Image.Exif()
    exif[0x010F] = "Phone"
    exif.get_ifd(0x8825)[1] = "N"
    p = manager.post(f"{API}/plants/{p['id']}/photos", files=picture(exif=exif)).json()
    for w in photos.WIDTHS:
        with Image.open(photos.path(p["photos"][0], w)) as img:
            assert not dict(img.getexif()) and img.format == "WEBP" and img.width <= w


def test_home_shortcuts_show_a_plant_that_fits(client, manager):
    assert client.get(f"{API}/needs").json() == []
    p = live_plant(manager)
    seen = {n["id"]: n for n in client.get(f"{API}/needs").json()}
    assert "tall" in seen and seen["tall"]["photo"] == p["photos"][0] and "shade" not in seen


def test_hidden_plant_keeps_its_name_in_an_old_order(world):
    number = world.order()
    world.db.get(m.Plant, world.size.plant_id).active = False
    world.db.commit()
    assert world.customer.get(f"{API}/orders/{number}").json()["items"][0]["name"] == "Plant 1"
