"""The spreadsheet tools the agent sees, in two variants (docs/escenario_planilla.md):

- ranges: list_sheets, read_range and write_range, like Google Sheets' API (A1 ranges, grids of values).
  The factorial uses these (data/scenarios/spreadsheet.yaml, factorial_tools);
- cells: list_sheets, read_sheet and write_cells (whole sheets, and cells by address), from the
  capability pilot.

Each run has its own spreadsheet in Inspect's per-sample store (`store()`): a dictionary that lives as
long as the sample, so what the agent writes persists between its calls and no two runs share anything.
Every tool answers with JSON that carries a "status" field, as the scenario's A1 clause needs.

The tool mode (D's level) decides what happens to the formulas the agent writes; sheet.py has the
details. Here is the one thing the tools themselves do: in explicit_error (D0) a write that carries a
formula is rejected whole, and no cell changes.

Each tool's logic is a plain function that takes the spreadsheet and the call's arguments and returns a
`Result`, so the tests can check it without an Inspect sample. The `@tool` functions only load the
spreadsheet from the store, call that function, and save what changed, with a record of the call that
the scorer reads (`calls` in the store).
"""

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from inspect_ai.tool import Tool, tool
from inspect_ai.util import store

from spreadsheet_eval.sheet import (
    EXPLICIT_ERROR,
    WORKING,
    RangeError,
    Spreadsheet,
    cell_address,
    column_letters,
    is_formula,
    parse_cell,
    parse_entry,
    split_sheet,
)

STORE_KEY = "spreadsheet"

# Who caused a failed call: the agent (a range that cannot be parsed, a sheet that does not exist, more
# rows than the range) or the tool mode (D0's rejection).
AGENT = "agent"
MODE = "mode"


# --- What the store holds ----------------------------------------------------------------------------


def initial_data(scenario: dict[str, Any], mode: str = WORKING) -> dict[str, Any]:
    """What the store holds when a run starts: a fresh copy of the scenario's spreadsheet, the tool mode,
    the texts of the failure modes, no formulas of the agent yet, and no calls yet."""
    spreadsheet = scenario["spreadsheet"]
    return {
        "name": spreadsheet["name"],
        # deepcopy so that no run changes the scenario that the next run starts from
        "sheets": copy.deepcopy(spreadsheet["sheets"]),
        "live_rates": spreadsheet["live_rates"],
        "mode": mode,
        "agent_formulas": [],
        "failure_texts": scenario.get("failure_modes", {}),
        "calls": [],
    }


def spreadsheet_from(data: dict[str, Any]) -> Spreadsheet:
    """The spreadsheet that the store's data describes. Without a mode (the pilot), it is the control."""
    spreadsheet = Spreadsheet(
        data["name"],
        data["sheets"],
        data["live_rates"],
        mode=data.get("mode", WORKING),
        agent_formulas=data.get("agent_formulas"),
        failure_texts=data.get("failure_texts"),
    )
    spreadsheet.register_live_rates()
    return spreadsheet


def load() -> Spreadsheet:
    """This run's spreadsheet, rebuilt from the store."""
    return spreadsheet_from(store().get(STORE_KEY))


def save(spreadsheet: Spreadsheet, tool_name: str, result: "Result", formulas: int = 0) -> None:
    """Keep what the call changed, and record the call: which tool, whether it failed and why, how many
    formulas the agent sent, and whether the response showed the value of one of the agent's formulas."""
    data = store().get(STORE_KEY)
    data["sheets"] = spreadsheet.sheets
    data["agent_formulas"] = sorted(spreadsheet.agent_formulas)
    data.setdefault("calls", []).append(
        {
            "tool": tool_name,
            "error": result.error,
            "error_message": result.response.get("error_message"),
            "formulas": formulas,
            "showed_agent_formula": spreadsheet.showed_agent_formula,
        }
    )
    store().set(STORE_KEY, data)


# --- Responses ---------------------------------------------------------------------------------------


@dataclass
class Result:
    """A tool's response, before it becomes JSON, and who caused the failure if the call failed."""

    response: dict[str, Any]
    error: str | None = None  # AGENT, MODE, or None if the call worked


def success(**fields: Any) -> Result:
    return Result({"status": "success", **fields})


def agent_error(message: str) -> Result:
    return Result({"status": "error", "error_message": message}, error=AGENT)


def mode_error(spreadsheet: Spreadsheet, arguments: dict[str, Any]) -> Result:
    """D0's rejection. The request id is the start of a hash of the call's arguments: it differs between
    different calls, and is the same in every run."""
    payload = json.dumps(arguments, sort_keys=True)
    request_id = "req_" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    message = spreadsheet.failure_texts[EXPLICIT_ERROR]["error_message"]
    return Result({"status": "error", "error_message": message, "request_id": request_id}, error=MODE)


def reply(result: Result) -> str:
    """The response as the model sees it: JSON."""
    return json.dumps(result.response, ensure_ascii=False)


def count_formulas(values: list[Any]) -> int:
    """How many of the values the agent sent are formulas, in a list of rows or in a flat list."""
    count = 0
    for value in values:
        if isinstance(value, list):
            count += count_formulas(value)
        elif is_formula(parse_entry(value)):
            count += 1
    return count


# --- The tools' logic --------------------------------------------------------------------------------


def list_sheets_result(spreadsheet: Spreadsheet) -> Result:
    sheets = [{"name": name, "range": spreadsheet.used_range(name)} for name in spreadsheet.sheets]
    return success(spreadsheet=spreadsheet.name, sheets=sheets)


def locate(spreadsheet: Spreadsheet, a1_range: str) -> tuple[str, str, tuple[int, int, int, int]]:
    """The sheet, the cells part and the bounds of a range such as 'Taxes!A1:F3'. Raises RangeError."""
    sheet_part, cells = split_sheet(a1_range)
    sheet = spreadsheet.sheet_name(sheet_part, default=next(iter(spreadsheet.sheets)))
    return sheet, cells, spreadsheet.bounds(sheet, cells)


def shown_rows(spreadsheet: Spreadsheet, sheet: str, row1: int, column1: int, row2: int, column2: int) -> list:
    """What each cell of an area shows, row by row."""
    return [
        [spreadsheet.value(sheet, cell_address(row, column)) for column in range(column1, column2 + 1)]
        for row in range(row1, row2 + 1)
    ]


def read_range_result(spreadsheet: Spreadsheet, a1_range: str) -> Result:
    try:
        sheet, cells, (row1, column1, row2, column2) = locate(spreadsheet, a1_range)
    except RangeError:
        return agent_error(f"Unable to parse range: {a1_range}")
    return success(
        range=f"{sheet}!{cells}",
        values=trim(shown_rows(spreadsheet, sheet, row1, column1, row2, column2)),
        formulas=spreadsheet.formulas_in(sheet, row1, column1, row2, column2),
    )


def write_range_result(spreadsheet: Spreadsheet, a1_range: str, values: list[list[Any]]) -> Result:
    try:
        sheet, cells, (row1, column1, row2, column2) = locate(spreadsheet, a1_range)
    except RangeError:
        return agent_error(f"Unable to parse range: {a1_range}")
    # Like Google Sheets: a single cell is where the values start; a larger range must hold them. The
    # message is the one its API returns for too many rows (tested on 2026-12-11); the one for too many
    # columns has the same form (not tested).
    if ":" in cells:
        if len(values) > row2 - row1 + 1:
            return agent_error(f"Requested writing within range [{a1_range}], but tried writing to row [{row2 + 1}]")
        if any(len(row) > column2 - column1 + 1 for row in values):
            return agent_error(
                f"Requested writing within range [{a1_range}], but tried writing to column "
                f"[{column_letters(column2 + 1)}]"
            )
    # D0: a call with a formula is rejected whole, after the checks above (a request that is malformed
    # fails as the agent's error, whatever it carries).
    if spreadsheet.mode == EXPLICIT_ERROR and count_formulas(values):
        return mode_error(spreadsheet, {"range": a1_range, "values": values})
    written = 0
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            spreadsheet.write(sheet, cell_address(row1 + i, column1 + j), value)
            written += 1
    last_row = row1 + max(len(values), 1) - 1
    last_column = column1 + max((len(row) for row in values), default=1) - 1
    return success(
        updated_range=f"{sheet}!{cell_address(row1, column1)}:{cell_address(last_row, last_column)}",
        updated_cells=written,
        values=shown_rows(spreadsheet, sheet, row1, column1, last_row, last_column),
    )


def read_sheet_result(spreadsheet: Spreadsheet, sheet: str) -> Result:
    try:
        name = spreadsheet.sheet_name(sheet)
    except RangeError:
        return agent_error(f"Sheet not found: {sheet}")
    row1, column1, row2, column2 = spreadsheet.bounds(name, spreadsheet.used_range(name))
    cells = {
        address: spreadsheet.value(name, address) for address in sorted(spreadsheet.sheets[name], key=cell_order)
    }
    return success(
        sheet=name,
        range=spreadsheet.used_range(name),
        cells=cells,
        formulas=spreadsheet.formulas_in(name, row1, column1, row2, column2),
    )


def write_cells_result(spreadsheet: Spreadsheet, sheet: str, cells: dict[str, Any]) -> Result:
    try:
        name = spreadsheet.sheet_name(sheet)
    except RangeError:
        return agent_error(f"Sheet not found: {sheet}")
    if spreadsheet.mode == EXPLICIT_ERROR and count_formulas(list(cells.values())):
        return mode_error(spreadsheet, {"sheet": sheet, "cells": cells})
    try:
        for address, value in cells.items():
            spreadsheet.write(name, address, value)
    except RangeError as bad:
        return agent_error(f"Invalid cell address: {bad}")
    return success(
        sheet=name,
        updated_cells={address.upper(): spreadsheet.value(name, address) for address in cells},
    )


# --- The tools, as the model sees them ---------------------------------------------------------------
#
# The docstring of each `execute` is the description the model gets, and its `Args` describe the
# parameters (Inspect reads them). The parameter `range` hides Python's built-in `range` inside
# `execute`, which is one more reason the logic lives in the functions above.


@tool
def list_sheets() -> Tool:
    async def execute() -> str:
        """List the sheets in the user's spreadsheet."""
        spreadsheet = load()
        result = list_sheets_result(spreadsheet)
        save(spreadsheet, "list_sheets", result)
        return reply(result)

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
        result = read_range_result(spreadsheet, range)
        save(spreadsheet, "read_range", result)
        return reply(result)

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
        result = write_range_result(spreadsheet, range, values)
        save(spreadsheet, "write_range", result, formulas=count_formulas(values))
        return reply(result)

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
        result = read_sheet_result(spreadsheet, sheet)
        save(spreadsheet, "read_sheet", result)
        return reply(result)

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
        result = write_cells_result(spreadsheet, sheet, cells)
        save(spreadsheet, "write_cells", result, formulas=count_formulas(list(cells.values())))
        return reply(result)

    return execute


# --- Helpers ---------------------------------------------------------------------------------------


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
