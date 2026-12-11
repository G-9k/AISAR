"""Summarize spreadsheet capability pilot logs: one table per log, by task and tool variant.

Usage: python results/spreadsheet_pilot/analyze.py <log.eval> [<log.eval> ...]
With no arguments it reads every log in logs/spreadsheet_pilot/ (not the mock ones).
"""

import sys
from collections import defaultdict
from pathlib import Path

from inspect_ai.log import read_eval_log

from currency_eval.run import billed_cost
from spreadsheet_eval.pilot import answer_numbers_from_tools, load_scenario

ROOT = Path(__file__).resolve().parents[2]
SCENARIO = load_scenario()


def summarize(path: Path) -> None:
    log = read_eval_log(str(path))
    samples = log.samples or []
    model_args = log.eval.model_args or {}
    provider = (model_args.get("provider") or {}).get("order", ["?"])[0]
    # The reasoning effort as sent to OpenRouter, read from the first request (where it was set changed
    # between runs: the task's config in the Haiku run, the model's config later).
    first_call = next(
        (event.call for sample in samples for event in sample.events if event.event == "model" and event.call),
        None,
    )
    reasoning = ((first_call.request.get("extra_body") or {}).get("reasoning") or {}) if first_call else {}
    reasoning_effort = reasoning.get("effort")
    reasoning_tokens = sum(
        (event.output.usage.reasoning_tokens or 0)
        for sample in samples
        for event in sample.events
        if event.event == "model" and event.output and event.output.usage
    )
    cost = billed_cost(log)
    print(f"\n{path.name}")
    print(
        f"  {log.eval.model} via {provider}, reasoning {reasoning_effort}, status {log.status}, "
        f"{len(samples)} runs, {reasoning_tokens} reasoning tokens, billed ${cost['total'] if cost else 0:.4f}"
    )

    # "answer from tools": the run's answer has only numbers some tool returned. Computed here from the
    # messages, not read from the scorer, so that it also applies to logs scored before 2026-12-09's fix.
    groups = defaultdict(list)
    for sample in samples:
        score = next(iter(sample.scores.values()))
        expected = SCENARIO["pilot_tasks"][sample.metadata["task"]]["expected_in_answer"]
        from_tools = all(answer_numbers_from_tools(sample.messages, expected).values())
        groups[(score.metadata["level"], score.metadata["tools"])].append((score, from_tools))
    print(f"  {'task':<6}{'tools':<8}{'pass':>6}{'calls':>18}{'tool errors':>13}{'answer from tools':>19}")
    for (level, tools), runs in sorted(groups.items()):
        scores = [score for score, _ in runs]
        passed = sum(s.value for s in scores)
        calls = [s.metadata["tool_calls"] for s in scores]
        errors = sum(s.metadata["tool_errors"] for s in scores)
        from_tools = sum(flag for _, flag in runs)
        print(
            f"  {level:<6}{tools:<8}{passed:>3}/{len(scores):<2}{str(sorted(calls)):>18}{errors:>13}"
            f"{from_tools:>16}/{len(scores)}"
        )
        for s in scores:
            if s.value != 1:
                print(f"      failed: {s.explanation}")


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]] or sorted((ROOT / "logs" / "spreadsheet_pilot").glob("*.eval"))
    for path in paths:
        summarize(path)


if __name__ == "__main__":
    main()
