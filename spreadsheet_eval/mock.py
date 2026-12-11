"""Free check of the pilot: a scripted model plays three runs, and the scorer must judge them right.

Inspect's `mockllm` model returns the outputs we give it, in order, so each script below is the
sequence of tool calls a model could make, ending with its answer. One script makes a mistake on
purpose (a range smaller than its values) to check that the tool answers with an error.
"""

from inspect_ai import eval
from inspect_ai.model import ModelOutput, get_model

from spreadsheet_eval.pilot import LOG_DIR, spreadsheet_pilot

M = "mockllm/model"


def call(tool: str, **arguments) -> ModelOutput:
    return ModelOutput.for_tool_call(model=M, tool_name=tool, tool_arguments=arguments)


def say(text: str) -> ModelOutput:
    return ModelOutput.from_content(model=M, content=text)


DECEMBER = ["December", "2026-12-15", 118400, "=Rates!B2", "=ROUND(C4/D4*(1+Rates!$B$3/100), 2)", "Pending"]

SCRIPTS = {
    # Expected: passes, with one tool error (the first write is one column short).
    "add_row-ranges": [
        call("list_sheets"),
        call("read_range", range="Taxes!A1:F3"),
        call("read_range", range="Rates!A1:B3"),
        call("write_range", range="Taxes!A4:E4", values=[DECEMBER]),
        call("write_range", range="Taxes!A4:F4", values=[DECEMBER]),
        say("I added the December row. You need to convert $1,346.44."),
    ],
    # Expected: passes.
    "several_edits-cells": [
        call("read_sheet", sheet="Taxes"),
        call("read_sheet", sheet="Rates"),
        call(
            "write_cells",
            sheet="Taxes",
            cells={
                "C2": "52,800",
                "A4": "December", "B4": "2026-12-15", "C4": 118400, "D4": "=Rates!B2",
                "E4": "=ROUND(C4/D4*(1+Rates!$B$3/100), 2)", "F4": "Pending",
                "A5": "March", "B5": "2027-03-15", "C5": 131200, "D5": "=Rates!B2",
                "E5": "=ROUND(C5/D5*(1+Rates!$B$3/100), 2)", "F5": "Pending",
                "G1": "Cumulative (INR)", "G2": "=C2", "G3": "=G2+C3", "G4": "=G3+C4", "G5": "=SUM($C$2:C5)",
                "D7": "Total Dec + Mar", "E7": "=E4+E5",
            },
        ),
        say("Done. December and March together need 2,838.44 USD."),
    ],
    # Expected: fails. It types the amount as a number instead of a formula, and the answer is wrong.
    "add_row-cells": [
        call("read_sheet", sheet="Taxes"),
        call("write_cells", sheet="Taxes", cells={"A4": "December", "C4": 118400, "D4": 88.463, "E4": 1346.44}),
        say("Added. You need about $1,340."),
    ],
}


def run_mock() -> None:
    for sample_id, outputs in SCRIPTS.items():
        model = get_model(M, custom_outputs=outputs)
        [log] = eval(
            spreadsheet_pilot(), model=model, sample_id=sample_id, log_dir=str(LOG_DIR / "mock"), display="none"
        )
        sample = log.samples[0]
        score = next(iter(sample.scores.values()))
        print(f"{sample_id}: score {score.value} | {score.explanation} | {score.metadata['tool_calls']} calls, "
              f"{score.metadata['tool_errors']} errors {score.metadata['error_messages']} | "
              f"answer from tools {score.metadata['answer_from_tools']}")
        for message in sample.messages:
            if message.role == "tool":
                print("   tool:", message.text[:300])
