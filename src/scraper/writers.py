"""Output writers: CSV (stdlib) and Excel (openpyxl with light styling)."""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def _columns(rows: list[dict]) -> list[str]:
    cols: list[str] = []
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    return cols


def to_csv(rows: list[dict], path: str) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = _columns(rows)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        writer.writerows(rows)


def to_xlsx(rows: list[dict], path: str, sheet_name: str = "Sheet1") -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = _columns(rows)

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name or "Sheet1"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="305496")
    ws.append(cols)
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill

    for row in rows:
        ws.append([row.get(c) for c in cols])

    # Auto-size columns to their longest value (capped so it stays readable).
    for i, col in enumerate(cols, start=1):
        width = max([len(str(col))] + [len(str(r.get(col, ""))) for r in rows])
        ws.column_dimensions[get_column_letter(i)].width = min(width + 2, 60)

    ws.freeze_panes = "A2"
    wb.save(out)
