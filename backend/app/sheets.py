"""The look and the safety rules that every Excel file from MetroBloom shares."""

import io
from datetime import datetime
from typing import NamedTuple

from fastapi import Response
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from . import clock

ORANGE, INK, MUTED, GROUND, RULE = "FF5500", "14110F", "6B6561", "F4F5F5", "DDDFDF"
fill = lambda colour: PatternFill("solid", fgColor=colour)
font = lambda size=10, bold=False, color=INK: Font("Arial", size, bold=bold, color=color)
LEFT = ("text", "day")
LINE = Side("thin", color=RULE)
FORMATS = {
    "number": '#,##0;-#,##0;"-"',
    "percent": "0.0%",
    "when": "d mmm yyyy, h:mm AM/PM",
    "day": "ddd, d mmm yyyy",
    "text": "General",
}


def rupees(n: float) -> str:
    """Commas as in India: 1,23,456.00. Excel cannot do that for every size of number with one format."""
    groups = r"##\,##\,##\,##0.00" if abs(n) >= 1e7 else r"##\,##\,##0.00" if abs(n) >= 1e5 else "#,##0.00"
    return f'"₹"{groups};-"₹"{groups};"-"'


class Column(NamedTuple):
    name: str
    kind: str = "text"
    width: int = 14


def put(cell: Cell, value, kind: str = "text", **look) -> None:
    """Text stays text, so a name that starts like a formula is never run. Times are written as in India."""
    if isinstance(value, datetime):
        value = value.astimezone(clock.IST).replace(tzinfo=None)
    if kind == "rupees" and value is not None:
        value = value / 100
    cell.value = ILLEGAL_CHARACTERS_RE.sub("", value) if isinstance(value, str) else value
    if isinstance(value, str):
        cell.data_type = "s"
    cell.number_format = rupees(value or 0) if kind == "rupees" else FORMATS[kind]
    cell.font = font(**look)
    cell.alignment = Alignment("left" if kind in LEFT else "right", "center", wrap_text=kind == "text", indent=1)


def page(book: Workbook, name: str, title: str, line: str, widths: list[int], note: str = "") -> Worksheet:
    """A new sheet with the orange band on top and a line or two under it. Its table starts in row 4."""
    ws = book.create_sheet(name)
    ws.sheet_view.showGridLines = False
    for n, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(n)].width = w
        ws.cell(1, n).fill = fill(ORANGE)
    put(ws["A1"], title, size=20, bold=True, color="FFFFFF")
    put(ws["A2"], line, color=MUTED)
    put(ws["A3"], note or None, color=MUTED)
    ws["A1"].alignment = ws["A2"].alignment = ws["A3"].alignment = Alignment("left", "center", indent=1)
    ws.row_dimensions[1].height, ws.row_dimensions[2].height, ws.row_dimensions[3].height = 40, 24, 24
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage, ws.page_setup.fitToHeight = True, 0
    ws.oddFooter.left.text, ws.oddFooter.right.text = "MetroBloom", "Page &P of &N"
    return ws


def table(ws: Worksheet, top: int, columns: list[Column], rows: list, total: list | None = None, nothing: str = "Nothing in these dates.") -> int:
    """Writes the names, the rows and the sum, and returns the next free row."""
    for n, c in enumerate(columns, 1):
        cell = ws.cell(top, n)
        put(cell, c.name, bold=True, color="FFFFFF")
        cell.fill, cell.alignment = fill(INK), Alignment("left" if c.kind in LEFT else "right", "center", wrap_text=True, indent=1)
    ws.row_dimensions[top].height = 32
    wide = [ws.column_dimensions[get_column_letter(n + 1)].width for n in range(len(columns))]
    for r, row in enumerate([*rows, *([total] if total and rows else [])], top + 1):
        ws.row_dimensions[r].height = None if any(isinstance(v, str) and len(v) > w - 2 for v, w in zip(row, wide, strict=True)) else 20
        last = total is not None and r == top + 1 + len(rows)
        for n, (c, value) in enumerate(zip(columns, row, strict=True), 1):
            cell = ws.cell(r, n)
            put(cell, value, c.kind, bold=last)
            cell.border = Border(top=Side("thin", color=INK)) if last else Border(bottom=LINE)
    if not rows:
        put(ws.cell(top + 1, 1), nothing, color=MUTED)
        ws.cell(top + 1, 1).alignment = Alignment("left", "center", indent=1)
    return top + 2 + max(len(rows), 1) + bool(total and rows)


def sheet(book: Workbook, name: str, title: str, line: str, columns: list[Column], rows: list, total: list | None = None, note: str = "") -> Worksheet:
    """One table on a sheet of its own. The names stay in view, and the rows can be sorted and filtered."""
    ws = page(book, name, title, line, [c.width for c in columns], note)
    table(ws, 4, columns, rows, total)
    ws.freeze_panes, ws.print_title_rows = "B5", "4:4"
    if rows:
        for n, c in enumerate(columns, 1):  # room for the filter button
            if c.kind not in LEFT:
                ws.cell(4, n).alignment = Alignment("right", "center", wrap_text=True, indent=2)
        ws.auto_filter.ref = f"A4:{get_column_letter(len(columns))}{4 + len(rows)}"
    return ws


def answer(book: Workbook, name: str) -> Response:
    out = io.BytesIO()
    book.save(out)
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"', "Cache-Control": "no-store"})
