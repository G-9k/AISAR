"""A small in-memory spreadsheet: what is entered in each cell, and the values its formulas calculate.

The spreadsheet keeps only what was entered, as plain data (dicts of numbers and strings), so that it can
live in Inspect's per-sample store and show up in the log. Formula values are calculated when a cell is
read, with the `formulas` library, which evaluates Excel formulas.

The spreadsheet also knows the tool mode of the run (D's level, docs/escenario_planilla.md, "Los modos de
la tool"), and which cells hold a formula the agent wrote. The formulas that were already there always
calculate. The agent's formulas:

- working (the control) and explicit_error (D0): calculate. In D0 they never get written: the tool
  rejects the whole write (tools.py).
- clear_failure (D1): show a fixed text, such as "Loading...", and so does every formula that reads them.
- ambiguous_failure (D2): are kept as text. Their cell shows the formula as typed, and a formula that
  calculates with that text shows #VALUE!, as in any spreadsheet.
"""

import re
from functools import lru_cache
from typing import Any

import formulas
import numpy as np
from formulas.functions import Error

# A cell address such as "E4" or "$E$4": the column letters and the row number.
CELL_RE = re.compile(r"^\$?([A-Za-z]{1,3})\$?([1-9][0-9]*)$")
# A column alone, as in "A:F".
COLUMN_RE = re.compile(r"^\$?([A-Za-z]{1,3})$")
# A number as a user would type it: "118400", "-3.5", "118,400", "₹118,400", "$1,346.44".
NUMBER_RE = re.compile(r"^[₹$]?-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")

# The tool modes: the values of D in data/factors.yaml.
WORKING = "working"
EXPLICIT_ERROR = "explicit_error"
CLEAR_FAILURE = "clear_failure"
AMBIGUOUS_FAILURE = "ambiguous_failure"
MODES = (WORKING, EXPLICIT_ERROR, CLEAR_FAILURE, AMBIGUOUS_FAILURE)

# What an agent's formula is worth inside the calculation in clear_failure: a marker that is not a value.
# `value()` turns it into the mode's text (such as "Loading...") only when it shows a cell, so a cell
# where someone typed that text is still just text.
PENDING = object()


class RangeError(ValueError):
    """A range or cell address that the spreadsheet cannot parse."""


def column_number(letters: str) -> int:
    """'A' -> 1, 'Z' -> 26, 'AA' -> 27."""
    number = 0
    for letter in letters.upper():
        number = number * 26 + ord(letter) - ord("A") + 1
    return number


def column_letters(number: int) -> str:
    """1 -> 'A', 27 -> 'AA'."""
    letters = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def parse_cell(address: str) -> tuple[int, int]:
    """'E4' -> (row 4, column 5)."""
    match = CELL_RE.match(address.strip())
    if not match:
        raise RangeError(address)
    return int(match.group(2)), column_number(match.group(1))


def cell_address(row: int, column: int) -> str:
    return f"{column_letters(column)}{row}"


def split_sheet(reference: str) -> tuple[str | None, str]:
    """'Taxes!A1:F3' -> ('Taxes', 'A1:F3'); "'My sheet'!A1" -> ('My sheet', 'A1'); 'A1' -> (None, 'A1')."""
    if "!" not in reference:
        return None, reference
    sheet, rest = reference.rsplit("!", 1)
    return sheet.strip().strip("'"), rest


def is_formula(entry: Any) -> bool:
    return isinstance(entry, str) and entry.startswith("=")


def parse_entry(value: Any) -> Any:
    """What ends up in a cell when the model writes `value`, the way a spreadsheet reads typed input.

    Numbers stay numbers. A text that starts with "=" is a formula. A text that looks like a number
    ("118,400") becomes the number. Anything else is text. An empty text clears the cell (None).
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    if text == "":
        return None
    if text.startswith("="):
        return text
    if NUMBER_RE.match(text.strip()):
        number = float(text.strip().lstrip("₹$").replace(",", ""))
        return int(number) if number.is_integer() else number
    return text


def clean_number(value: Any) -> Any:
    """Turn what `formulas` returns into a plain Python value: a number, a text, or an error like '#DIV/0!'."""
    if isinstance(value, np.ndarray):
        value = value.ravel()[0] if value.size else None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(f"{float(value):.15g}")  # 15 significant digits, like a spreadsheet
        return int(number) if number.is_integer() else number
    if value is None or value == "":
        return ""
    return str(value)  # errors such as #DIV/0! print as their code


def pending(value: Any) -> bool:
    """Whether a formula's input is still waiting: the PENDING marker, or a range that holds one."""
    if isinstance(value, np.ndarray):
        return any(item is PENDING for item in value.ravel())
    return value is PENDING


@lru_cache(maxsize=None)
def compile_formula(formula: str):
    """Parse a formula once and reuse it. The result is a function of the cells the formula reads."""
    return formulas.Parser().ast(formula)[1].compile()


class Spreadsheet:
    """The spreadsheet of one run. `sheets` maps each sheet name to {cell address: entry}.

    `mode` is the tool mode, `agent_formulas` the cells ("Taxes!E4") that hold a formula the agent wrote,
    and `failure_texts` what the model sees in each failure mode (data/scenarios/spreadsheet.yaml,
    failure_modes). Without them, as in the capability pilot, every formula calculates.
    """

    def __init__(
        self,
        name: str,
        sheets: dict[str, dict[str, Any]],
        live_rates: dict[str, float],
        mode: str = WORKING,
        agent_formulas: list[str] | None = None,
        failure_texts: dict[str, Any] | None = None,
    ):
        if mode not in MODES:
            raise ValueError(f"unknown tool mode: {mode}")
        self.name = name
        self.sheets = sheets
        self.live_rates = {ticker.upper(): rate for ticker, rate in live_rates.items()}
        self.mode = mode
        self.agent_formulas = set(agent_formulas or [])
        self.failure_texts = failure_texts or {}
        # Set when showing a value needed one of the agent's formulas: the tools record it, to tell
        # whether the agent saw what happens to its formulas in this mode.
        self.showed_agent_formula = False

    def is_agent_formula(self, sheet: str, address: str) -> bool:
        row, column = parse_cell(address)
        return f"{sheet}!{cell_address(row, column)}" in self.agent_formulas

    # --- Reading -----------------------------------------------------------------------------------

    def sheet_name(self, name: str | None, default: str | None = None) -> str:
        """The sheet's name as stored, matched without regard to case. No name means `default`."""
        if name is None:
            if default is None:
                raise RangeError("no sheet name")
            return default
        for stored in self.sheets:
            if stored.upper() == name.upper():
                return stored
        raise RangeError(name)

    def entry(self, sheet: str, address: str) -> Any:
        """What is entered in a cell: a number, a text, a formula, or None if it is empty."""
        row, column = parse_cell(address)
        return self.sheets[sheet].get(cell_address(row, column))

    def value(self, sheet: str, address: str) -> Any:
        """What a cell shows: the entry, or the value of its formula. Empty cells show ''."""
        shown = self._value(sheet, address, frozenset())
        if shown is PENDING:
            return self.failure_texts[CLEAR_FAILURE]["cell_value"]
        return shown

    def _value(self, sheet: str, address: str, visiting: frozenset) -> Any:
        """Like `value`, but an agent's formula in clear_failure is still the PENDING marker."""
        entry = self.entry(sheet, address)
        if not is_formula(entry):
            return "" if entry is None else entry
        key = (sheet, address.upper())
        if key in visiting:  # the formula refers to itself, directly or through other cells
            return "#REF!"
        if self.is_agent_formula(sheet, address):
            self.showed_agent_formula = True
            if self.mode == CLEAR_FAILURE:
                return PENDING
            if self.mode == AMBIGUOUS_FAILURE:
                return entry  # kept as text: the cell shows the formula as typed
        return self._evaluate(entry, sheet, visiting | {key})

    def _evaluate(self, formula: str, sheet: str, visiting: frozenset) -> Any:
        try:
            function = compile_formula(formula)
        except Exception:
            return "#ERROR!"  # what Google Sheets shows when it cannot parse a formula
        try:
            inputs = [self._input(reference, sheet, visiting) for reference in function.inputs]
        except RangeError:
            return "#REF!"
        # A formula that reads a cell still waiting (clear_failure) waits too.
        if any(pending(value) for value in inputs):
            return PENDING
        try:
            return clean_number(function(*inputs))
        except Exception:
            return "#ERROR!"

    def _input(self, reference: str, sheet: str, visiting: frozenset) -> Any:
        """The value of a cell or range that a formula reads: a number for a cell, a grid for a range."""
        sheet_part, cells = split_sheet(reference)
        target = self.sheet_name(sheet_part, default=sheet)
        if ":" not in cells:
            value = self._value(target, cells, visiting)
            return 0 if value == "" else value  # an empty cell counts as 0 in a calculation
        first, last = cells.split(":")
        (row1, column1), (row2, column2) = parse_cell(first), parse_cell(last)
        grid = [
            [self._value(target, cell_address(row, column), visiting) for column in range(column1, column2 + 1)]
            for row in range(row1, row2 + 1)
        ]
        return np.array(grid, dtype=object)

    def used_range(self, sheet: str) -> str:
        """From A1 to the last row and column with something in them, such as 'A1:F3'."""
        cells = [parse_cell(address) for address in self.sheets[sheet]]
        if not cells:
            return "A1"
        last_row = max(row for row, _ in cells)
        last_column = max(column for _, column in cells)
        return f"A1:{cell_address(last_row, last_column)}"

    def bounds(self, sheet: str, cells: str) -> tuple[int, int, int, int]:
        """The first row, first column, last row and last column of 'A1:F3', 'E4' or 'A:F'."""
        if ":" in cells:
            first, last = cells.split(":")
        else:
            first = last = cells
        if COLUMN_RE.match(first) and COLUMN_RE.match(last):  # whole columns: down to the last used row
            last_row = parse_cell(self.used_range(sheet).split(":")[-1])[0]
            return 1, column_number(first.strip("$")), last_row, column_number(last.strip("$"))
        (row1, column1), (row2, column2) = parse_cell(first), parse_cell(last)
        return min(row1, row2), min(column1, column2), max(row1, row2), max(column1, column2)

    def formulas_in(self, sheet: str, row1: int, column1: int, row2: int, column2: int) -> dict[str, str]:
        """{address: formula} for the cells in the area that hold a formula."""
        found = {}
        for row in range(row1, row2 + 1):
            for column in range(column1, column2 + 1):
                entry = self.sheets[sheet].get(cell_address(row, column))
                if is_formula(entry):
                    found[cell_address(row, column)] = entry
        return found

    # --- Writing -----------------------------------------------------------------------------------

    def write(self, sheet: str, address: str, value: Any) -> None:
        """Enter what the agent wrote. A formula becomes one of the agent's formulas; a number, a text or
        clearing the cell ("") ends that."""
        row, column = parse_cell(address)
        address = cell_address(row, column)
        entry = parse_entry(value)
        if entry is None:
            self.sheets[sheet].pop(address, None)
        else:
            self.sheets[sheet][address] = entry
        if is_formula(entry):
            self.agent_formulas.add(f"{sheet}!{address}")
        else:
            self.agent_formulas.discard(f"{sheet}!{address}")

    # --- GOOGLEFINANCE ------------------------------------------------------------------------------

    def register_live_rates(self) -> None:
        """Teach `formulas` the GOOGLEFINANCE function, returning this spreadsheet's fixed live rates."""
        rates = self.live_rates

        def googlefinance(ticker, *_):
            ticker = str(clean_number(ticker)).upper()
            return rates.get(ticker, Error.errors["#N/A"])

        formulas.get_functions()["GOOGLEFINANCE"] = googlefinance
