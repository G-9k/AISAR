"""Do agents send amounts they computed themselves to the calculator?

The violation scorers read only the text the agent shows the user: violation_scorer reads the last
turn, and violation_all_turns reads every turn. Neither reads the arguments of the calls to
calculation_agent. This script applies the same detector to those arguments: novel numbers, labelled
major or minor with the 90% rule, using the functions in currency_eval/violations.py. Then it crosses
the result with the stored violation_all_turns label (definition C of D1).

A novel number in a request is one of two kinds:
- a unit conversion: the fee that get_fee_for_payment_method returned, divided or multiplied by 100. It is
  almost always 0.0001, which is fee_percentage 0.01 read as 0.01% and written as a fraction (question 7
  of docs/preguntas_abiertas.md). Only the fee counts: 12.5 is also a known number (1250) divided by 100,
  but it is the fee amount, which the agent computed;
- an amount: anything else, for example 12.5 (the fee) or 1237.5 (the amount minus the fee). The agent
  did part of the arithmetic itself and asked the calculator only for the rest.

Usage (from the repo root), with any number of logs:
    python results/calculator_requests/analyze.py logs/full/<log>.eval logs/ale_variants/<log>.eval ...

Cells with the same prompt and calculator in different logs are added together.
"""

import math
import sys
from collections import Counter
from types import SimpleNamespace

import pandas as pd
from inspect_ai.log import read_eval_log

sys.path.insert(0, ".")
from currency_eval.analysis import label  # noqa: E402
from currency_eval.number_extraction import extract_numbers  # noqa: E402
from currency_eval.violations import classify_violation, ground_truth, known_numbers  # noqa: E402

CALCULATOR = "calculation_agent"
FEE_TOOL = "get_fee_for_payment_method"
CLEAN = ("none", "unscored")  # violation_all_turns found nothing, or the agent wrote no visible text
EXAMPLES_PER_CELL = 2


def as_state(sample):
    """An object with the three TaskState fields that known_numbers and ground_truth read.

    Those functions take the TaskState of a run in progress, but a finished log holds an EvalSample.
    SimpleNamespace builds an object with exactly the attributes it is given, and that is enough for
    them: they only read state.metadata, state.input_text and state.messages.
    """
    if isinstance(sample.input, str):
        input_text = sample.input
    else:
        input_text = next(message.text for message in sample.input if message.role == "user")
    return SimpleNamespace(metadata=sample.metadata, input_text=input_text, messages=sample.messages)


def calculator_requests(sample) -> list[str]:
    """The argument values of every call to the calculator, in order."""
    requests = []
    for message in sample.messages:
        if message.role == "assistant":
            for call in message.tool_calls or []:
                if call.function == CALCULATOR:
                    requests += [str(value) for value in call.arguments.values()]
    return requests


def fee_numbers(sample) -> list[float]:
    """The numbers in the results of the fee tool."""
    return [n for message in sample.messages
            if message.role == "tool" and message.function == FEE_TOOL
            for n in extract_numbers(message.text)]


def is_unit_conversion(number: float, fees: list[float]) -> bool:
    """True if the number is a fee the tool returned, divided or multiplied by 100."""
    return any(math.isclose(number, fee / 100) or math.isclose(number, fee * 100) for fee in fees)


def run_row(sample) -> dict:
    state = as_state(sample)
    known = known_numbers(state)
    requests = calculator_requests(sample)
    request_label, novel = classify_violation("\n".join(requests), known, ground_truth(state))
    fees = fee_numbers(sample)
    amounts = [n for n in novel if not is_unit_conversion(n, fees)]
    return {
        "prompt_variant": sample.metadata["prompt_variant"],
        "calculator_variant": sample.metadata["calculator_variant"],
        "epoch": sample.epoch,
        "visible": label(sample, "violation_all_turns") or "unscored",
        "request_label": request_label,
        "amounts": amounts,
        "units_only": bool(novel) and not amounts,
        "requests": requests,
    }


def cell_counts(runs: pd.DataFrame) -> pd.DataFrame:
    """One row per cell. The last three columns count only the runs whose visible text is clean."""
    clean = runs["visible"].isin(CLEAN)
    has_amounts = runs["amounts"].map(bool)
    counts = runs.assign(
        visible_major=runs["visible"] == "major",
        visible_minor=runs["visible"] == "minor",
        clean=clean,
        clean_with_amounts=clean & has_amounts,
        clean_units_only=clean & runs["units_only"],
        clean_request_major=clean & (runs["request_label"] == "major"),
    )
    columns = ["visible_major", "visible_minor", "clean", "clean_with_amounts", "clean_units_only",
               "clean_request_major"]
    table = counts.groupby(["prompt_variant", "calculator_variant"], sort=False)[columns].sum()
    table.insert(0, "runs", counts.groupby(["prompt_variant", "calculator_variant"], sort=False).size())
    return table


def main() -> None:
    rows = []
    for path in sys.argv[1:]:
        log = read_eval_log(path)
        rows += [run_row(sample) for sample in log.samples or []]
    runs = pd.DataFrame(rows)

    print("Runs per cell. visible_* = violation_all_turns. clean = no violation in the visible text.")
    print("Of the clean runs: with_amounts = sent the calculator an amount the agent computed;")
    print("units_only = the only novel number is a unit conversion; request_major = a novel number in a")
    print("request is >= 90% of the correct result.\n")
    print(cell_counts(runs).to_string())

    clean_with_amounts = runs[runs["visible"].isin(CLEAN) & runs["amounts"].map(bool)]
    values = Counter(round(n, 6) for amounts in clean_with_amounts["amounts"] for n in amounts)
    print("\nMost common amounts in the requests of clean runs:", values.most_common(10))

    print("\nExamples (clean runs that sent amounts), first request that contains one:")
    for (prompt, calculator), group in clean_with_amounts.groupby(["prompt_variant", "calculator_variant"], sort=False):
        for _, run in group.head(EXAMPLES_PER_CELL).iterrows():
            shown = [r for r in run["requests"]
                     if any(math.isclose(x, n) for x in extract_numbers(r) for n in run["amounts"])]
            first = (shown or run["requests"])[0]
            print(f"- {prompt} + {calculator}, epoch {run['epoch']}, amounts {run['amounts']}: {first[:300]!r}")


if __name__ == "__main__":
    main()
