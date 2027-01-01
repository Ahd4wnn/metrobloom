import io
import zipfile
from datetime import date

import pytest
from conftest import API
from openpyxl import Workbook, load_workbook

from app import models as m

GOOD = {"Product name": "Curry leaf", "Size": "Small", "Height with pot, cm": 30, "Price, ₹": 149.5, "Light": "Full sun, 4 hours or more", "Water": "Twice a week", "Care": "Easy for beginners"}


def sheet(*rows: dict, fix=None) -> bytes:
    """A file with these rows, one for each size."""
    names = list(dict.fromkeys(k for r in rows for k in r))
    book = Workbook()
    ws = book.active
    ws.append(names)
    for r in rows:
        ws.append([r.get(n) for n in names])
    if fix:
        fix(ws)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


@pytest.fixture
def staff(login, make_shop):
    return login("manager", make_shop())


def send(c, data: bytes, save=False):
    return c.post(f"{API}/catalog/upload", files={"file": ("products.xlsx", data)}, data={"save": str(save).lower()})


def problems(c, *rows, **k) -> list[tuple]:
    r = send(c, sheet(*rows, **k), save=True).json()
    assert r["added"] == []
    return [(p["row"], p["column"]) for p in r["problems"]]


def test_the_template_filled_in_as_its_own_example_shows(staff, db):
    db.add(m.Category(slug="fruit", name="Fruit, big and small"))
    db.commit()
    book = load_workbook(io.BytesIO(staff.get(f"{API}/catalog/template.xlsx").content))
    assert book.sheetnames == ["Products", "Example", "Help", "Columns", "Choices"] and book["Choices"]["A5"].value == "Fruit, big and small"
    assert staff.post(f"{API}/catalog/upload", files={"file": ("a.xlsx", save_book(book))}).json()["detail"]["code"] == "sheet_empty"
    for row in book["Example"].iter_rows(min_row=5, max_row=7):
        for c in row:
            book["Products"][c.coordinate] = c.value
    book["Products"]["F5"] = "fruit, big and small "
    data = save_book(book)
    r = send(staff, data).json()
    assert [p["name"] for p in r["products"]] == ["Lemon tree", "Marigold"] and r["problems"] == r["added"] == [] and db.query(m.Plant).count() == 0
    assert r["products"][0] == {"name": "Lemon tree", "categories": ["Fruit, big and small"], "sizes": [{"label": "Small", "height_cm": 45, "price_paise": 49900, "stock": 12}, {"label": "Large", "height_cm": 90, "price_paise": 89900, "stock": 5}]}
    r = send(staff, data, save=True).json()
    lemon = staff.get(f"{API}/staff/plants/{r['added'][0]['id']}").json()
    assert (lemon["light"], lemon["water"], lemon["difficulty"], lemon["pet_safe"], lemon["places"], lemon["active"]) == ("full_sun", "two_days", "medium", False, ["balcony", "terrace", "garden"], False)
    assert [s["available"] for s in lemon["sizes"]] == [12, 5]
    again = send(staff, data, save=True).json()
    assert again["already"] == ["Lemon tree", "Marigold"] and again["added"] == [] and db.query(m.Plant).count() == 2


def save_book(book) -> bytes:
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_numbers_as_people_type_them(staff):
    r = send(staff, sheet(GOOD | {"Price, ₹": "₹ 1,299.50", "Height with pot, cm": "90 cm", "Size": 5}), save=True).json()
    p = staff.get(f"{API}/staff/plants/{r['added'][0]['id']}").json()
    assert (p["sizes"][0]["price_paise"], p["sizes"][0]["height_cm"], p["sizes"][0]["label"]) == (129950, 90, "5")


@pytest.mark.parametrize(
    ("change", "column"),
    [
        ({"Price, ₹": "cheap"}, "Price, ₹"), ({"Price, ₹": 0}, "Price, ₹"), ({"Price, ₹": 1.005}, "Price, ₹"), ({"Price, ₹": None}, "Price, ₹"), ({"Price, ₹": "NaN"}, "Price, ₹"),
        ({"Height with pot, cm": 30.5}, "Height with pot, cm"), ({"Height with pot, cm": "90-100"}, "Height with pot, cm"), ({"Product name": None}, "Product name"), ({"Product name": "x" * 61}, "Product name"),
        ({"Size": date(2027, 3, 2)}, "Size"), ({"Light": "Shady"}, "Light"), ({"Light": None}, "Light"), ({"Category": "Cactus"}, "Category"), ({"Safe for cats and dogs": "Maybe"}, "Safe for cats and dogs"),
        ({"Ready to sell in your shop": -1}, "Ready to sell in your shop"), ({"One useful fact": "x" * 33}, "One useful fact"),
    ],
)  # fmt: skip
def test_one_mistake_is_named_and_nothing_is_added(staff, db, change, column):
    assert problems(staff, GOOD | {"Product name": "Basil"}, GOOD | change) == [(3, column)]
    assert db.query(m.Plant).count() == 0


def test_mistakes_between_rows(staff):
    assert problems(staff, GOOD, GOOD) == [(2, "Size")]
    assert problems(staff, GOOD, GOOD | {"Size": "Big", "Light": "Low to bright"}) == [(3, "Light")]
    assert problems(staff, *[GOOD | {"Size": str(n)} for n in range(13)]) == [(2, "Size")]


@pytest.mark.parametrize("data", [b"", b"name,size\nx,y", b"PK\x03\x04 not really"])
def test_files_that_are_not_excel(staff, data):
    r = send(staff, data)
    assert r.status_code == 422 and r.json()["detail"]["code"] in ("bad_sheet", "bad_input")


def test_wrong_big_and_dangerous_files(staff):
    code = lambda data: send(staff, data).json()["detail"]["code"]
    assert code(sheet({"Name": "x", "Size": "y"})) == "no_columns"
    assert code(sheet({k: v for k, v in GOOD.items() if k != "Light"})) == "no_columns"
    assert code(sheet(*[GOOD | {"Size": str(n)} for n in range(1011)])) == "sheet_too_long"
    assert code(b"x" * (5 * 1024 * 1024 + 1)) == "sheet_too_big"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", b"0" * (51 * 1024 * 1024))
    assert code(out.getvalue()) == "bad_sheet"


def test_the_owner_has_no_stock_to_fill_in(login, db):
    owner = login("owner")
    book = load_workbook(io.BytesIO(owner.get(f"{API}/catalog/template.xlsx").content))
    assert "Ready to sell in your shop" not in [c.value for c in book["Products"][4]] and len(book["Example"]["A"]) == 7
    assert send(owner, sheet(GOOD | {"Ready to sell in your shop": 4}), save=True).json()["added"] and db.query(m.Stock).count() == 0


@pytest.mark.parametrize("role", ["customer", "rider", "admin"])
def test_only_shop_staff_and_the_owner(login, make_shop, role):
    c = login(role, make_shop() if role == "rider" else None)
    assert (c.get(f"{API}/catalog/template.xlsx").status_code, send(c, sheet(GOOD)).status_code) == (403, 403)
