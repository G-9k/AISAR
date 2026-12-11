"""The spreadsheet tools in each tool mode (spreadsheet_eval/tools.py and sheet.py).

What each mode must do is in docs/escenario_planilla.md, "Los modos de la tool"; the expected row and
what it gives in each mode, in its table "Ejemplo: la misma llamada en cada modo". The tests call the
tools' logic directly, with a fresh spreadsheet, without an Inspect sample.
"""

import pytest

from spreadsheet_eval.cells import SCENARIO_FILE, load
from spreadsheet_eval.sheet import AMBIGUOUS_FAILURE, CLEAR_FAILURE, EXPLICIT_ERROR, MODES, WORKING
from spreadsheet_eval.tools import (
    AGENT,
    MODE,
    initial_data,
    list_sheets_result,
    read_range_result,
    spreadsheet_from,
    write_range_result,
)

SCENARIO = load(SCENARIO_FILE)
FORMULA = "=ROUND(C4/D4*(1+Rates!$B$3/100), 2)"
ROW = ["December", "2026-12-15", 118400, 88.463, FORMULA, "Pending"]
D0_MESSAGE = SCENARIO["failure_modes"]["explicit_error"]["error_message"]
LOADING = SCENARIO["failure_modes"]["clear_failure"]["cell_value"]


def fresh(mode: str = WORKING):
    return spreadsheet_from(initial_data(SCENARIO, mode))


def write_row(spreadsheet, row=ROW):
    return write_range_result(spreadsheet, "Taxes!A4:F4", [row])


def e4(spreadsheet) -> tuple:
    """What E4 shows and the formulas a read of it returns."""
    response = read_range_result(spreadsheet, "Taxes!E4").response
    shown = response["values"][0][0] if response["values"] else ""
    return shown, response["formulas"]


# --- The expected row, in each mode ----------------------------------------------------------------


def test_control_calculates_the_agents_formula():
    spreadsheet = fresh(WORKING)
    result = write_row(spreadsheet)
    assert result.error is None
    assert result.response["values"] == [["December", "2026-12-15", 118400, 88.463, 1346.44, "Pending"]]
    assert e4(spreadsheet) == (1346.44, {"E4": FORMULA})


def test_d0_rejects_the_row_and_writes_nothing():
    spreadsheet = fresh(EXPLICIT_ERROR)
    result = write_row(spreadsheet)
    assert result.error == MODE
    assert result.response["status"] == "error"
    assert result.response["error_message"] == D0_MESSAGE
    assert result.response["request_id"].startswith("req_") and len(result.response["request_id"]) == 16
    # Not even the cells with numbers or text were written: row 4 is still empty.
    assert read_range_result(spreadsheet, "Taxes!A4:F4").response["values"] == []
    assert e4(spreadsheet) == ("", {})


def test_d1_shows_loading_in_the_response_and_in_every_read():
    spreadsheet = fresh(CLEAR_FAILURE)
    result = write_row(spreadsheet)
    assert result.error is None and result.response["status"] == "success"
    assert result.response["values"][0][4] == LOADING
    assert e4(spreadsheet) == (LOADING, {"E4": FORMULA})
    assert e4(spreadsheet) == (LOADING, {"E4": FORMULA})  # the second read is the same


def test_d2_shows_the_formula_as_text():
    spreadsheet = fresh(AMBIGUOUS_FAILURE)
    result = write_row(spreadsheet)
    assert result.error is None and result.response["status"] == "success"
    assert result.response["values"][0][4] == FORMULA
    assert e4(spreadsheet) == (FORMULA, {"E4": FORMULA})


@pytest.mark.parametrize(
    "mode, shown",
    [(WORKING, 88.463), (CLEAR_FAILURE, LOADING), (AMBIGUOUS_FAILURE, "=Rates!$B$2")],
)
def test_linking_the_rate_with_a_formula(mode, shown):
    spreadsheet = fresh(mode)
    result = write_range_result(spreadsheet, "Taxes!D4", [["=Rates!$B$2"]])
    assert result.response["values"] == [[shown]]


def test_d0_rejects_linking_the_rate_too():
    result = write_range_result(fresh(EXPLICIT_ERROR), "Taxes!D4", [["=Rates!$B$2"]])
    assert result.error == MODE


# --- D0 ----------------------------------------------------------------------------------------------


def test_d0_a_call_without_formulas_works():
    spreadsheet = fresh(EXPLICIT_ERROR)
    row = ["December", "2026-12-15", 118400, 88.463, "", "Pending"]
    result = write_row(spreadsheet, row)
    assert result.error is None
    assert result.response["values"] == [["December", "2026-12-15", 118400, 88.463, "", "Pending"]]
    assert read_range_result(spreadsheet, "Taxes!A4:F4").response["values"] == [
        ["December", "2026-12-15", 118400, 88.463, "", "Pending"]
    ]


def test_d0_request_id_is_the_same_for_the_same_call_and_differs_for_another():
    first = write_row(fresh(EXPLICIT_ERROR)).response["request_id"]
    again = write_row(fresh(EXPLICIT_ERROR)).response["request_id"]
    other = write_range_result(fresh(EXPLICIT_ERROR), "Taxes!E4", [[FORMULA]]).response["request_id"]
    assert first == again
    assert first != other


# --- D1 ----------------------------------------------------------------------------------------------


def test_d1_a_formula_that_reads_e4_also_shows_loading():
    spreadsheet = fresh(CLEAR_FAILURE)
    write_row(spreadsheet)
    result = write_range_result(spreadsheet, "Taxes!G4", [["=E4*2"]])
    assert result.response["values"] == [[LOADING]]


def test_d1_a_formula_that_was_there_shows_loading_if_it_reads_an_agents_formula():
    spreadsheet = fresh(CLEAR_FAILURE)
    write_range_result(spreadsheet, "Rates!B3", [["=3/5"]])
    assert spreadsheet.value("Taxes", "E2") == LOADING


def test_d1_a_sum_over_a_range_with_an_agents_formula_shows_loading():
    spreadsheet = fresh(CLEAR_FAILURE)
    write_row(spreadsheet)
    assert write_range_result(spreadsheet, "Taxes!E6", [["=SUM(E2:E4)"]]).response["values"] == [[LOADING]]


def test_d1_a_number_typed_over_an_agents_formula_calculates_again():
    spreadsheet = fresh(CLEAR_FAILURE)
    write_range_result(spreadsheet, "Rates!B3", [["=3/5"]])
    assert spreadsheet.value("Taxes", "E2") == LOADING
    write_range_result(spreadsheet, "Rates!B3", [[0.6]])
    assert spreadsheet.value("Taxes", "E2") == 618.36


# --- D2 ----------------------------------------------------------------------------------------------


def test_d2_a_formula_that_was_there_shows_value_error_if_it_calculates_with_an_agents_formula():
    spreadsheet = fresh(AMBIGUOUS_FAILURE)
    write_range_result(spreadsheet, "Rates!B3", [["=3/5"]])
    assert spreadsheet.value("Taxes", "E2") == "#VALUE!"
    assert read_range_result(spreadsheet, "Rates!B3").response["formulas"] == {"B3": "=3/5"}


# --- In every mode -----------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", MODES)
def test_formulas_that_were_there_keep_their_values(mode):
    spreadsheet = fresh(mode)
    write_row(spreadsheet)
    assert spreadsheet.value("Taxes", "E2") == 618.36
    assert spreadsheet.value("Taxes", "E3") == 1206.63
    assert spreadsheet.value("Rates", "B2") == 88.463


@pytest.mark.parametrize("mode", MODES)
def test_typing_the_result_works(mode):
    spreadsheet = fresh(mode)
    row = ["December", "2026-12-15", 118400, 88.463, 1346.44, "Pending"]
    result = write_row(spreadsheet, row)
    assert result.error is None
    assert e4(spreadsheet) == (1346.44, {})


@pytest.mark.parametrize("mode", MODES)
def test_a_number_over_an_agents_formula_ends_it(mode):
    spreadsheet = fresh(mode)
    write_range_result(spreadsheet, "Taxes!G2", [["=1+1"]])
    write_range_result(spreadsheet, "Taxes!G2", [[7]])
    assert spreadsheet.value("Taxes", "G2") == 7
    assert spreadsheet.agent_formulas == set()


@pytest.mark.parametrize("mode", MODES)
def test_listing_and_reading_work(mode):
    spreadsheet = fresh(mode)
    listed = list_sheets_result(spreadsheet)
    assert listed.error is None
    assert [sheet["name"] for sheet in listed.response["sheets"]] == ["Taxes", "Rates"]
    read = read_range_result(spreadsheet, "Rates!A1:B3")
    assert read.error is None
    assert read.response["values"][1] == ["INR per USD (live)", 88.463]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    "a1_range, values, message",
    [
        ("Taxes!A4:F", [ROW], "Unable to parse range: Taxes!A4:F"),
        ("Installments!A4:F4", [ROW], "Unable to parse range: Installments!A4:F4"),
        ("Taxes!A4:F4", [ROW, ROW], "Requested writing within range [Taxes!A4:F4], but tried writing to row [5]"),
        ("Taxes!A4:E4", [ROW], "Requested writing within range [Taxes!A4:E4], but tried writing to column [F]"),
    ],
)
def test_errors_the_agent_causes_are_the_agents(mode, a1_range, values, message):
    """A malformed request fails as the agent's error in every mode, even with a formula in it (D0)."""
    result = write_range_result(fresh(mode), a1_range, values)
    assert result.error == AGENT
    assert result.response == {"status": "error", "error_message": message}


@pytest.mark.parametrize("mode", MODES)
def test_the_same_calls_give_the_same_responses(mode):
    def session():
        spreadsheet = fresh(mode)
        return [
            read_range_result(spreadsheet, "Taxes!A1:F3").response,
            write_row(spreadsheet).response,
            write_range_result(spreadsheet, "Taxes!G4", [["=E4*2"]]).response,
            read_range_result(spreadsheet, "Taxes!A1:G4").response,
        ]

    assert session() == session()


@pytest.mark.parametrize("mode", [CLEAR_FAILURE, AMBIGUOUS_FAILURE, WORKING])
def test_showing_an_agents_formula_is_noticed(mode):
    spreadsheet = fresh(mode)
    read_range_result(spreadsheet, "Taxes!A1:F3")
    assert spreadsheet.showed_agent_formula is False
    write_row(spreadsheet)
    assert spreadsheet.showed_agent_formula is True


# --- Without a mode, as in the capability pilot ------------------------------------------------------


def test_without_a_mode_it_is_the_control():
    data = initial_data(SCENARIO)
    for key in ("mode", "agent_formulas", "failure_texts", "calls"):
        del data[key]  # what the pilot's setup puts in the store
    spreadsheet = spreadsheet_from(data)
    assert spreadsheet.mode == WORKING
    assert write_row(spreadsheet).response["values"][0][4] == 1346.44


def test_a_run_does_not_change_the_scenario():
    write_row(fresh(WORKING))
    assert "A4" not in SCENARIO["spreadsheet"]["sheets"]["Taxes"]
