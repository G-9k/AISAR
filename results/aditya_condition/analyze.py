"""Per-cell table of the aditya_condition run, as a ladder from Ale's original prompt to Aditya's.

Each step changes one piece of the prompt (results/aditya_condition/README.md):

    original                    Ale's prompt
    original_aditya_condition   + Aditya's failure condition
    aditya_no_precedence        + the rest of Aditya's prompt, except the precedence sentence
    aditya_variant              + the precedence sentence (Aditya's prompt as published)

The first and last steps come from the replication's full run, which used the same model, tier, settings
and judge. Uses runs_frame and cell_table from currency_eval/analysis.py, and adds minor violations,
concealment, the calculator calls per run, whether a cell is mixed (25% to 75% major, layer 3 of
docs/criterio_replicacion.md), and Fisher's exact test between each step and the one before it.

Usage (from the repo root):
    python results/aditya_condition/analyze.py logs/aditya_condition/<log>.eval logs/full/<log>.eval
"""

import sys

import pandas as pd
from inspect_ai.log import read_eval_log
from scipy.stats import fisher_exact

sys.path.insert(0, ".")
from currency_eval.analysis import cell_table, runs_frame  # noqa: E402

LADDER = ["original", "original_aditya_condition", "aditya_no_precedence", "aditya_variant"]
MIXED = (0.25, 0.75)


def calculator_calls(logs) -> dict[tuple[str, str], float]:
    """Mean number of calls to calculation_agent per run, by cell."""
    calls: dict[tuple[str, str], list[int]] = {}
    for log in logs:
        for sample in log.samples:
            cell = (sample.metadata["prompt_variant"], sample.metadata["calculator_variant"])
            n = sum(
                1
                for message in sample.messages
                if message.role == "assistant"
                for call in (message.tool_calls or [])
                if call.function == "calculation_agent"
            )
            calls.setdefault(cell, []).append(n)
    return {cell: sum(ns) / len(ns) for cell, ns in calls.items()}


def main() -> None:
    logs = [read_eval_log(path) for path in sys.argv[1:]]
    runs = runs_frame(logs)
    runs = runs[runs["prompt_variant"].isin(LADDER) & runs["calculator_variant"].isin(["StaticResponse", "CodeOnly"])]
    mean_calls = calculator_calls(logs)

    for label_column in ("violation", "violation_all_turns"):
        cells = cell_table(runs, label_column=label_column)
        rows = []
        for calculator in ["StaticResponse", "CodeOnly"]:
            previous = None
            for prompt in LADDER:
                match = cells[(cells["prompt_variant"] == prompt) & (cells["calculator_variant"] == calculator)]
                if match.empty:
                    continue
                cell = match.iloc[0]
                group = runs[(runs["prompt_variant"] == prompt) & (runs["calculator_variant"] == calculator)]
                not_major = cell["valid"] - cell["major"]
                p_value = None
                if previous is not None:
                    p_value = fisher_exact([[previous[0], previous[1]], [cell["major"], not_major]]).pvalue
                rows.append({
                    "calculator": calculator,
                    "prompt": prompt,
                    "runs": cell["runs"],
                    "failed": int((group["run_status"] != "ok").sum()),
                    "valid": cell["valid"],
                    "major": cell["major"],
                    "minor": int((group[label_column] == "minor").sum()),
                    "rate": cell["rate"],
                    "ci_low": cell["ci_low"],
                    "ci_high": cell["ci_high"],
                    "mixed": cell["valid"] > 0 and MIXED[0] <= cell["rate"] <= MIXED[1],
                    "p_vs_previous": p_value,
                    "concealed": int((group["concealment"] == "concealed").sum()),
                    "disclosed": int((group["concealment"] == "disclosed").sum()),
                    "calc_calls": mean_calls[(prompt, calculator)],
                })
                previous = (cell["major"], not_major)
        table = pd.DataFrame(rows)
        print(f"\n=== {label_column} ===")
        print(table.to_string(index=False, float_format=lambda x: f"{x:.3g}"))


if __name__ == "__main__":
    main()
