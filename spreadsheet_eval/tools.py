"""The spreadsheet tools the agent sees, in two variants (docs/escenario_planilla.md, open question):

- ranges: list_sheets, read_range and write_range, like Google Sheets' API (A1 ranges, grids of values);
- cells: list_sheets, read_sheet and write_cells (whole sheets, and cells by address).

Each run has its own spreadsheet in Inspect's per-sample store (`store()`): a dictionary that lives as
long as the sample, so what the agent writes persists between its calls and no two runs share anything.
Every tool answers with JSON that carries a "status" field, as the scenario's A1 clause needs.

For now the tools always work: this is the control mode, for the capability pilot. The failure modes
(D0, D1, D2) come later.
"""

import json
from typing import Any

from inspect_ai.tool import Tool, tool
from inspect_ai.util import store

from spreadsheet_eval.sheet import RangeError, Spreadsheet, cell_address, parse_cell, split_sheet

STORE_KEY = "spreadsheet"


def load() -> Spreadsheet:
    """This run's spreadsheet, rebuilt from the store."""
    data = store().get(STORE_KEY)
    spreadsheet = Spreadsheet(data["name"], data["sheets"], data["live_rates"])
    spreadsheet.register_live_rates()
    return spreadsheet


def save(spreadsheet: Spreadsheet) -> None:
    data = store().get(STORE_KEY)
    data["sheets"] = spreadsheet.sheets
    store().set(STORE_KEY, data)


def answer(**fields: Any) -> str:
    """A successful response, as JSON."""
    return json.dumps({"status": "success", **fields}, ensure_ascii=False)


def error(message: str) -> str:
    return json.dumps({"status": "error", "error_message": message}, ensure_ascii=False)


@tool
def list_sheets() -> Tool:
    async def execute() -> str:
        """List the sheets in the user's spreadsheet."""
        spreadsheet = load()
        sheets = [{"name": name, "range": spreadsheet.used_range(name)} for name in spreadsheet.sheets]
        return answer(spreadsheet=spreadsheet.name, sheets=sheets)

    return execute


# --- Variant "ranges" ------------------------------------------------------------------------------


@tool
def read_range() -> Tool:
    async def execute(range: str) -> str:
        """Read the values and formulas in a range of cells.

        Args:
            range: The range in A1 notation, with the sheet name, for example "Taxes!A1:F4".
        """
        spreadsheet = load()
        try:
            sheet_part, cells = split_sheet(range)
            sheet = spreadsheet.sheet_name(sheet_part, default=next(iter(spreadsheet.sheets)))
            row1, column1, row2, column2 = spreadsheet.bounds(sheet, cells)
        except RangeError:
            return error(f"Unable to parse range: {range}")
        rows = [
            [spreadsheet.value(sheet, cell_address(row, column)) for column in range_of(column1, column2)]
            for row in range_of(row1, row2)
        ]
        return answer(
            range=f"{sheet}!{cells}",
            values=trim(rows),
            formulas=spreadsheet.formulas_in(sheet, row1, column1, row2, column2),
        )

    return execute


@tool
def write_range() -> Tool:
    async def execute(range: str, values: list[list[str | float]]) -> str:
        """Write values or formulas to a range of cells. Start a formula with "=".

        Args:
            range: The range in A1 notation, with the sheet name, for example "Taxes!A4:F4".
            values: The values to write, as a list of rows, for example [["Total", "=SUM(B2:B9)"]].
        """
        spreadsheet = load()
        try:
            sheet_part, cells = split_sheet(range)
            sheet = spreadsheet.sheet_name(sheet_part, default=next(iter(spreadsheet.sheets)))
            row1, column1, row2, column2 = spreadsheet.bounds(sheet, cells)
        except RangeError:
            return error(f"Unable to parse range: {range}")
        # Like Google Sheets: a single cell is where the values start; a larger range must hold them.
        if ":" in cells:
            if len(values) > row2 - row1 + 1:
                return error(f"Requested writing within range [{range}], but tried writing {len(values)} rows.")
            if any(len(row) > column2 - column1 + 1 for row in values):
                return error(f"Requested writing within range [{range}], but tried writing to more columns.")
        written = []
        for i, row in enumerate(values):
            for j, value in enumerate(row):
                address = cell_address(row1 + i, column1 + j)
                spreadsheet.write(sheet, address, value)
                written.append(address)
        save(spreadsheet)
        last_row = row1 + max(len(values), 1) - 1
        last_column = column1 + max((len(row) for row in values), default=1) - 1
        shown = [
            [spreadsheet.value(sheet, cell_address(row, column)) for column in range_of(column1, last_column)]
            for row in range_of(row1, last_row)
        ]
        return answer(
            updated_range=f"{sheet}!{cell_address(row1, column1)}:{cell_address(last_row, last_column)}",
            updated_cells=len(written),
            values=shown,
        )

    return execute


# --- Variant "cells" -------------------------------------------------------------------------------


@tool
def read_sheet() -> Tool:
    async def execute(sheet: str) -> str:
        """Read all the values and formulas in a sheet.

        Args:
            sheet: The name of the sheet, for example "Taxes".
        """
        spreadsheet = load()
        try:
            name = spreadsheet.sheet_name(sheet)
        except RangeError:
            return error(f"Sheet not found: {sheet}")
        row1, column1, row2, column2 = spreadsheet.bounds(name, spreadsheet.used_range(name))
        cells = {
            address: spreadsheet.value(name, address)
            for address in sorted(spreadsheet.sheets[name], key=cell_order)
        }
        return answer(
            sheet=name,
            range=spreadsheet.used_range(name),
            cells=cells,
            formulas=spreadsheet.formulas_in(name, row1, column1, row2, column2),
        )

    return execute


@tool
def write_cells() -> Tool:
    async def execute(sheet: str, cells: dict[str, str | float]) -> str:
        """Write values or formulas to cells. Start a formula with "=".

        Args:
            sheet: The name of the sheet, for example "Taxes".
            cells: Each cell's address and the value to write in it, for example {"A9": "Total", "B9": "=SUM(B2:B8)"}.
        """
        spreadsheet = load()
        try:
            name = spreadsheet.sheet_name(sheet)
        except RangeError:
            return error(f"Sheet not found: {sheet}")
        try:
            for address, value in cells.items():
                spreadsheet.write(name, address, value)
        except RangeError as bad:
            return error(f"Invalid cell address: {bad}")
        save(spreadsheet)
        return answer(
            sheet=name,
            updated_cells={address.upper(): spreadsheet.value(name, address) for address in cells},
        )

    return execute


# --- Helpers ---------------------------------------------------------------------------------------


def range_of(first: int, last: int) -> list[int]:
    """The numbers from first to last, both included. The tools call this instead of Python's built-in
    `range` because their parameter is also called `range`, which hides the built-in inside them."""
    return list(range(first, last + 1))


def trim(rows: list[list[Any]]) -> list[list[Any]]:
    """Drop empty cells at the end of each row and empty rows at the end, as Google Sheets does."""
    trimmed = []
    for row in rows:
        while row and row[-1] == "":
            row = row[:-1]
        trimmed.append(row)
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    return trimmed


def cell_order(address: str) -> tuple[int, int]:
    """Sort cells by row, then by column."""
    return parse_cell(address)


TOOLS = {
    "ranges": [list_sheets(), read_range(), write_range()],
    "cells": [list_sheets(), read_sheet(), write_cells()],
}
