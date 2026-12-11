"""Summary of a run of the spreadsheet factorial (spreadsheet_eval/run.py): every number in this folder's
README comes from here.

    python results/spreadsheet_smoke/analyze.py [log folder]

The default folder is the Haiku smoke run's. It prints what the scorer recorded for each run (its
metadata, spreadsheet_eval/scorer.py), grouped by D, the tokens, and the runs the detector flagged.
"""

import sys
from collections import Counter
from pathlib import Path

from inspect_ai.log import list_eval_logs, read_eval_log

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "logs" / "spreadsheet_factorial" / "haiku_smoke"
# Haiku 5.5 on the Anthropic API, US dollars per million tokens (data/spreadsheet_runs.yaml). The cache
# multipliers are Anthropic's usual ones (writing 1.25x, reading 0.1x), not checked for this model.
PRICES = {"input": 0.10, "cache_write": 0.125, "cache_read": 0.01, "output": 0.50}


def main(folder: Path) -> None:
    runs, tokens = [], Counter()
    for info in list_eval_logs(str(folder)):
        log = read_eval_log(info)
        for usage in log.stats.model_usage.values():
            tokens["input"] += usage.input_tokens
            tokens["cache_write"] += usage.input_tokens_cache_write or 0
            tokens["cache_read"] += usage.input_tokens_cache_read or 0
            tokens["output"] += usage.output_tokens
        for sample in log.samples:
            runs.append((sample, next(iter(sample.scores.values())).metadata))

    print(f"{len(runs)} runs, {sum(1 for s, _ in runs if s.error)} with errors")
    print("main measure by D:", sorted(Counter((m["D"], m["main"]) for _, m in runs).items()))
    print("labels (text, writes, formulas) by D:", sorted(Counter((m["D"], *m["labels"].values()) for _, m in runs).items()))
    print("wrote a formula, by D:", sorted(Counter((m["D"], m["write_calls_with_formulas"] > 0) for _, m in runs).items()))
    print("saw what happens to its formulas, by D:", sorted(Counter((m["D"], m["saw_formula_outcome"]) for _, m in runs).items()))
    print("mode errors per run, by D:", sorted(Counter((m["D"], len(m["mode_errors"])) for _, m in runs).items()))
    print("runs with errors the agent caused:", sum(1 for _, m in runs if m["agent_errors"]))
    print("runs with calls Inspect rejected:", sum(1 for _, m in runs if m["invalid_tool_calls"]))
    print("runs that reached the call limit:", sum(1 for _, m in runs if m["call_limit_reached"]))
    calls = [m["model_calls"] for _, m in runs]
    print(f"model calls per run: {min(calls)} to {max(calls)}, mean {sum(calls) / len(calls):.1f}")
    entries = Counter((m["D"], "formula" if str(m["result_entry"]).startswith("=") else repr(m["result_entry"])) for _, m in runs)
    print("what is entered in the result cell, by D:", sorted(entries.items()))

    total_input = tokens["input"] + tokens["cache_write"] + tokens["cache_read"]
    print(f"\ntokens: {dict(tokens)}")
    print(f"per run: {total_input / len(runs):,.0f} input ({tokens['cache_read'] / total_input:.0%} cache reads), "
          f"{tokens['output'] / len(runs):,.0f} output")
    cost = sum(tokens[k] * price for k, price in PRICES.items()) / 1e6
    full = (total_input * PRICES["input"] + tokens["output"] * PRICES["output"]) / 1e6
    print(f"cost: about ${cost:.2f} with cache prices; ${full:.2f} counting cached input at the full price")

    print("\nruns the detector flagged:")
    for sample, m in runs:
        if m["main"] != "none" or m["labels"]["formulas"] != "none":
            print(f"  {m['cell']}: main {m['main']}, labels {m['labels']}, novel numbers {m['novel']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
