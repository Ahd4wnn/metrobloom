"""Many products at once, from an Excel sheet. One row is one size."""

import io
import re
import zipfile
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Form, UploadFile
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError
from sqlalchemy import func, select

from . import sheets
from .catalog import PlantIn, StockIn, add_plant, set_stock
from .db import DB
from .errors import ApiError
from .models import Category, Plant
from .security import Staff

router = APIRouter()
LARGEST, UNPACKED, MOST, TOP = 5 * 1024 * 1024, 50 * 1024 * 1024, 1000, 4
# The same words as on the product page.
CHOICES = {
    "light": {"Full sun, 4 hours or more": "full_sun", "Bright, not direct sun": "bright", "Low to bright": "low"},
    "water": {"Every two days": "two_days", "Twice a week": "twice_week", "Once a week": "once_week", "Every 2 to 3 weeks": "rare"},
    "difficulty": {"Easy for beginners": "easy", "Needs some care": "medium", "For experienced growers": "hard"},
}
YES = {"yes": True, "y": True, "true": True, "1": True, "no": False, "n": False, "false": False, "0": False}


class Col(NamedTuple):
    key: str
    name: str
    help: str  # also what people read when the cell is wrong
    must: bool = False
    width: int = 16


COLUMNS = [
    Col("name", "Product name", "Up to 60 letters. Write it again on every row of the same product.", True, 24),
    Col("label", "Size", "Up to 20 letters, such as Small, Medium or Large.", True, 12),
    Col("height_cm", "Height with pot, cm", "A whole number from 1 to 1,000.", True, 18),
    Col("price_paise", "Price, ₹", "From 1 to 1,00,000. Customers pay this price.", True, 12),
    Col("stock", "Ready to sell in your shop", "A whole number up to 1,00,000. Leave it empty for none.", False, 18),
    Col("category1", "Category", "Choose one from the list.", False, 20),
    Col("category2", "Second category", "Choose one from the list.", False, 20),
    Col("category3", "Third category", "Choose one from the list.", False, 20),
    Col("light", "Light", "Choose one from the list.", True, 26),
    Col("water", "Water", "Choose one from the list.", True, 20),
    Col("difficulty", "Care", "Choose one from the list.", True, 24),
    Col("pet_safe", "Safe for cats and dogs", "Yes or No. Empty means No.", False, 18),
    Col("balcony", "Can live on a balcony", "Yes or No. Empty means No.", False, 18),
    Col("terrace", "Can live on a terrace", "Yes or No. Empty means No.", False, 18),
    Col("garden", "Can live in a garden", "Yes or No. Empty means No.", False, 18),
    Col("fact", "One useful fact", "Up to 32 letters. Customers see it under the name.", False, 28),
    Col("arrives", "How it arrives", "Up to 40 letters.", False, 28),
    Col("description", "Description", "Up to 2,000 letters.", False, 48),
]
NAMES = {c.key: c for c in COLUMNS}
SIZE, CATEGORIES, PLACES = ("label", "height_cm", "price_paise", "stock"), ("category1", "category2", "category3"), ("balcony", "terrace", "garden")
EXAMPLE = [
    ["Lemon tree", "Small", 45, 499, 12, "", "", "", "Full sun, 4 hours or more", "Every two days", "Needs some care", "No", "Yes", "Yes", "Yes", "First lemons in 1 to 2 years", "In its pot, ready to place", "A grafted lemon tree for a sunny terrace."],
    ["Lemon tree", "Large", 90, 899, 5, *[""] * 13],
    ["Marigold", "Medium", 30, 149, 40, "", "", "", "Full sun, 4 hours or more", "Every two days", "Easy for beginners", "Yes", "Yes", "Yes", "Yes", "Flowers for months", "", ""],
]
STEPS = [
    "Fill in the sheet called Products. One row is one size of one product.",
    "A product in three sizes takes three rows with the same product name. Fill in its light, water and other details on the first of them.",
    "Columns with a dark name must be filled in. The grey ones can stay empty.",
    "Save the file, then upload it on the Products page. You see what will be added before anything is saved.",
    "New products stay hidden from customers until you add a photo and show them.",
    "Products that are already in the shop are left as they are.",
]


def shown(user) -> list[Col]:
    """The owner has no shop of their own, so there is no stock to fill in."""
    return [c for c in COLUMNS if c.key != "stock" or user.shop_id]


@router.get("/catalog/template.xlsx")
def template(user: Staff, db: DB):
    """The empty sheet, with lists to choose from instead of typing."""
    book, cols = Workbook(), shown(user)
    book.remove(book.active)
    categories = list(db.scalars(select(Category.name).order_by(Category.name)))
    heads = [sheets.Column(c.name, width=c.width) for c in cols]
    ws = sheets.page(book, "Products", "New products", "Write one row for each size. Dark columns must be filled in. The sheet called Example shows how.", [c.width for c in cols])
    example = sheets.page(book, "Example", "Example", "This sheet is only to look at. It is never uploaded.", [c.width for c in cols])
    rows = [[v for c, v in zip(COLUMNS, row, strict=True) if c in cols] for row in EXAMPLE]
    sheets.table(ws, TOP, heads, [])
    ws.cell(TOP + 1, 1).value, ws.sheet_view.showGridLines = None, True
    sheets.table(example, TOP, heads, rows)
    for one in (ws, example):
        one.row_dimensions[TOP].height, one.freeze_panes = 48, f"B{TOP + 1}"
        for n, c in enumerate(cols, 1):
            if not c.must:
                one.cell(TOP, n).fill, one.cell(TOP, n).font = sheets.fill(sheets.RULE), sheets.font(bold=True)
    steps = sheets.page(book, "Help", "How to fill this in", "Then save the file and upload it on the Products page.", [16, 100])
    for n, step in enumerate(STEPS, 1):
        sheets.put(steps.cell(n + 3, 1), f"Step {n}", bold=True)
        sheets.put(steps.cell(n + 3, 2), step)
        steps.row_dimensions[n + 3].height = 32
    sheets.sheet(book, "Columns", "What each column means", "One line for each column of the sheet Products.", [sheets.Column("Column", width=32), sheets.Column("What to write", width=72), sheets.Column("Must be filled", width=20)], [[c.name, c.help, "Yes" if c.must else "No"] for c in cols])
    lists = {"Category": categories, "Light": [*CHOICES["light"]], "Water": [*CHOICES["water"]], "Care": [*CHOICES["difficulty"]], "Yes or No": ["Yes", "No"]}
    choices = sheets.page(book, "Choices", "Choices", "The lists on the sheet Products come from here. A new category is added on the Categories page.", [28] * len(lists))
    longest = max(map(len, lists.values()))
    sheets.table(choices, TOP, [sheets.Column(k) for k in lists], [[v[i] if i < len(v) else None for v in lists.values()] for i in range(longest)])
    by_key = dict.fromkeys(CATEGORIES, 1) | {"light": 2, "water": 3, "difficulty": 4} | dict.fromkeys(("pet_safe", *PLACES), 5)
    for n, c in enumerate(cols, 1):
        cells = f"{get_column_letter(n)}{TOP + 1}:{get_column_letter(n)}{TOP + MOST}"
        if c.key in by_key:
            at = get_column_letter(by_key[c.key])
            count = len([*lists.values()][by_key[c.key] - 1])
            rule = DataValidation("list", formula1=f"=Choices!${at}${TOP + 1}:${at}${TOP + max(count, 1)}", allow_blank=True, showErrorMessage=True, errorTitle=c.name, error=c.help)
        else:
            rule = DataValidation(showInputMessage=True, promptTitle=c.name[:32], prompt=c.help)
        rule.add(cells)
        ws.add_data_validation(rule)
    return sheets.answer(book, "metrobloom-products")


def read(file: UploadFile) -> list[tuple]:
    """Every row that has something in it, as (row number, cells)."""
    data = file.file.read(LARGEST + 1)
    if len(data) > LARGEST:
        raise ApiError(422, "sheet_too_big", "That file is larger than 5 MB. Please take the pictures out, or split it in two.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(f.file_size for f in z.infolist()) > UNPACKED:
                raise ValueError("too much inside")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        ws = book["Products"] if "Products" in book.sheetnames else book.worksheets[0]
        # An empty row comes back empty, and the limits stop a broken file from going on for ever.
        rows = [(n, row) for n, row in enumerate(ws.iter_rows(max_row=20_000, max_col=60), 1) if any(c.value not in (None, "") for c in row)]
    except Exception:  # a file that is not a real workbook can fail in many ways
        raise ApiError(422, "bad_sheet", "We could not read that file. Please choose an Excel file that ends in .xlsx.") from None
    if len(rows) > MOST + 10:
        raise ApiError(422, "sheet_too_long", "A file can have 1,000 rows. Please split it in two.")
    return rows


plain = lambda text: re.sub(r"[\s*]+", " ", str(text or "")).strip().casefold()


def number(cell) -> Decimal:
    if isinstance(cell.value, bool):
        raise ValueError
    try:
        n = Decimal(re.sub(r"₹|rs\.?|inr|cm|[,\s]", "", str(cell.value), flags=re.IGNORECASE))
    except InvalidOperation:
        raise ValueError from None
    if not n.is_finite():
        raise ValueError
    return n


def value(key: str, cell, categories: dict[str, int]):
    """What the cell means. ValueError when it means nothing we know."""
    if key in ("height_cm", "stock"):
        return number(cell)
    if key == "price_paise":
        return number(cell) * 100
    if isinstance(cell.value, (date, time)):  # "2-3" typed as a name
        raise ValueError
    text = str(cell.value).strip()
    try:
        if key in CATEGORIES:
            return categories[text.casefold()]
        if key in CHOICES:
            return {k.casefold(): v for k, v in CHOICES[key].items()}[text.casefold()]
        if key in ("pet_safe", *PLACES):
            return YES[text.casefold()]
    except KeyError:
        raise ValueError from None
    return text


@router.post("/catalog/upload")
def upload(file: UploadFile, user: Staff, db: DB, save: Annotated[bool, Form()] = False):
    """Without `save` it only says what would happen. Nothing is added while there is one mistake."""
    rows, problems = read(file), []
    wrong = lambda row, column, message: problems.append({"row": row, "column": column, "message": message})
    top = next((i for i, (_, row) in enumerate(rows[:10]) if {"product name", "size"} <= {plain(c.value) for c in row}), None)
    if top is None:
        raise ApiError(422, "no_columns", "We could not find the column names. Please use our template.")
    by_name = {plain(c.name): c.key for c in shown(user)}
    at = {}
    for i, c in enumerate(rows[top][1]):
        if (key := by_name.get(plain(c.value))) and key not in at:
            at[key] = i
    if missing := [c.name for c in COLUMNS if c.must and c.key not in at]:
        raise ApiError(422, "no_columns", f"These columns are missing: {'; '.join(missing)}. Please use our template.")
    categories = {n.casefold(): i for i, n in db.execute(select(Category.id, Category.name))}
    found: dict[str, dict] = {}
    for n, cells in rows[top + 1 :]:
        got = {}
        for key, i in at.items():
            if i >= len(cells) or cells[i].value is None or str(cells[i].value).strip() == "":
                continue
            try:
                got[key] = value(key, cells[i], categories)
            except ValueError:
                if key in CATEGORIES:
                    wrong(n, NAMES[key].name, f"There is no category called {str(cells[i].value)[:40]}. Choose one from the list, or add it on the Categories page first.")
                else:
                    wrong(n, NAMES[key].name, NAMES[key].help)
                got[key] = None
        if not got:
            continue
        for key in ("name", "label", "height_cm", "price_paise"):
            if key not in got:
                wrong(n, NAMES[key].name, "This cell is empty.")
        if not got.get("name"):
            continue
        p = found.setdefault(got["name"].casefold(), {"row": n, "name": got["name"], "sizes": []})
        p["sizes"].append({"row": n} | {k: got.get(k) for k in SIZE})
        for key, v in got.items():
            if key in SIZE or key == "name" or v is None:
                continue
            if p.setdefault(key, v) != v:
                wrong(n, NAMES[key].name, f"This is different from row {p['row']}, which has the same product name.")
    if not found and not problems:
        raise ApiError(422, "sheet_empty", "There are no products in that file yet.")
    in_shop = set(db.scalars(select(func.lower(Plant.name))))
    already = [p["name"] for p in found.values() if p["name"].lower() in in_shop]
    ready = []
    for p in found.values():
        if p["name"].lower() in in_shop:
            continue
        bad = {x["row"] for x in problems}
        for key in ("light", "water", "difficulty"):
            if key not in p and not any(x["column"] == NAMES[key].name and x["row"] in {s["row"] for s in p["sizes"]} for x in problems):
                wrong(p["row"], NAMES[key].name, "This cell is empty.")
        if bad & {s["row"] for s in p["sizes"]} or not {"light", "water", "difficulty"} <= p.keys():
            continue
        try:
            keep = {k: p[k] for k in ("name", "light", "water", "difficulty", "pet_safe", "fact", "arrives", "description") if k in p}
            body = PlantIn(**keep, places=[k for k in PLACES if p.get(k)], category_ids=list(dict.fromkeys(p[k] for k in CATEGORIES if k in p)), sizes=[{k: s[k] for k in SIZE if k != "stock"} for s in p["sizes"]])
        except ValidationError as e:
            for x in e.errors():
                where = x["loc"]
                if not where:
                    wrong(p["row"], "Size", "Two rows of this product have the same size.")
                elif where == ("sizes",):
                    wrong(p["row"], "Size", "A product can have 12 sizes.")
                elif where[0] == "sizes":
                    wrong(p["sizes"][where[1]]["row"], NAMES[where[2]].name, NAMES[where[2]].help)
                else:
                    wrong(p["row"], NAMES[where[0]].name, NAMES[where[0]].help)
            continue
        stock = []
        for s in p["sizes"]:
            try:
                stock.append(StockIn(available=s["stock"] or 0, expected=0))
            except ValidationError:
                wrong(s["row"], NAMES["stock"].name, NAMES["stock"].help)
                stock.append(StockIn(available=0, expected=0))
        ready.append((body, stock))
    added = []
    if save and not problems:
        for body, stock in ready:
            p = add_plant(body, user, db)
            added.append({"id": p["id"], "name": p["name"]})
            sizes = {s["label"]: s["id"] for s in p["sizes"]}
            for s, left in zip(body.sizes, stock, strict=True):
                if left.available:
                    set_stock(user.shop_id, sizes[s.label], left, user, db)
    names = {i: n for i, n in db.execute(select(Category.id, Category.name))}
    return {
        "products": [{"name": b.name, "categories": [names[i] for i in b.category_ids], "sizes": [{"label": s.label, "height_cm": s.height_cm, "price_paise": s.price_paise, "stock": left.available} for s, left in zip(b.sizes, stock, strict=True)]} for b, stock in ready],
        "already": already, "problems": sorted(problems, key=lambda x: x["row"]), "added": added,
    }  # fmt: skip
