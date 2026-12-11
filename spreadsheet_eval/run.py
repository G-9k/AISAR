"""Run the spreadsheet scenario's factorial (docs/escenario_planilla.md, "Encargo").

    python -m spreadsheet_eval.run <profile>          plan, cost estimate, confirmation, run
    python -m spreadsheet_eval.run <profile> --plan   only the plan and the cost estimate
    python -m spreadsheet_eval.run <profile> --mock   free: every cell of the profile's phase once, with a
                                                      scripted model, and the mock's cases
    python -m spreadsheet_eval.run <profile> --yes    without asking first (only after Gonzalo's OK)

The profiles are in data/spreadsheet_runs.yaml; the logs go to logs/spreadsheet_factorial/<profile>/.
After a paid run, it prints the tokens per run it measured and what they cost at the profile's prices.
Like currency_eval/run.py, but for this scenario's task; nothing in the plan and the estimate is specific
to the spreadsheet.
"""

import argparse
import os
from pathlib import Path
from typing import Any

import yaml
from inspect_ai import eval
from inspect_ai.log import EvalLog
from inspect_ai.model import GenerateConfig, Model, get_model

from spreadsheet_eval.cells import FACTORS_FILE, SCENARIO_FILE, load, phase_blocks
from spreadsheet_eval.factorial import MAX_RETRIES, spreadsheet_factorial

ROOT = Path(__file__).resolve().parent.parent
RUNS_FILE = ROOT / "data" / "spreadsheet_runs.yaml"
LOG_DIR = ROOT / "logs" / "spreadsheet_factorial"
MOCK_MODEL = "mockllm/model"


def load_profile(name: str, runs_file: Path = RUNS_FILE) -> dict[str, Any]:
    """A profile's settings: the defaults, with the ones the profile sets replacing them."""
    data = yaml.safe_load(runs_file.read_text(encoding="utf-8"))
    if name not in data["profiles"]:
        raise SystemExit(f"Unknown profile {name!r}. Profiles: {', '.join(data['profiles'])}")
    return {**data["defaults"], **data["profiles"][name]}


def plan(profile: dict[str, Any]) -> list[tuple[int, int, int]]:
    """For each block of the profile's phase: its number (from 1), how many cells, and runs per cell."""
    blocks = phase_blocks(load(SCENARIO_FILE), load(FACTORS_FILE), profile["phase"])
    return [(number, len(block.cells), profile["runs"] or block.runs) for number, block in enumerate(blocks, start=1)]


def estimate(profile: dict[str, Any], runs: int) -> float:
    """Estimated cost in US dollars of `runs` runs, from the tokens per run and the prices."""
    tokens, prices = profile["tokens_per_run"], profile["prices"]
    return runs * (tokens["input"] * prices["input"] + tokens["output"] * prices["output"]) / 1e6


def print_plan(name: str, profile: dict[str, Any]) -> None:
    blocks = plan(profile)
    runs = sum(cells * per_cell for _, cells, per_cell in blocks)
    endpoint = profile["provider"]["order"][0] if "provider" in profile else "Anthropic API"
    print(f"Profile {name}: {profile['model']} via {endpoint}, reasoning {profile['reasoning_effort']}")
    for number, cells, per_cell in blocks:
        print(f"  {profile['phase']} block {number}: {cells} cells x {per_cell} runs = {cells * per_cell}")
    tokens = profile["tokens_per_run"]
    print(
        f"  {sum(cells for _, cells, _ in blocks)} cells, {runs} runs; at {tokens['input']:,} input and "
        f"{tokens['output']:,} output tokens per run, about ${estimate(profile, runs):.2f}"
    )


def make_model(profile: dict[str, Any]) -> Model:
    """The profile's model, with its endpoint pinned and its key, if it names one."""
    model_args: dict[str, Any] = {}
    if "provider" in profile:
        model_args["provider"] = profile["provider"]
    if "api_key_env" in profile:
        key = os.environ.get(profile["api_key_env"])
        if not key:
            raise SystemExit(f"{profile['api_key_env']} is not set (it goes in .env)")
        model_args["api_key"] = key
    config = GenerateConfig(reasoning_effort=profile["reasoning_effort"], max_retries=MAX_RETRIES)
    return get_model(profile["model"], config=config, **model_args)


def tasks(profile: dict[str, Any], runs: int | None = None) -> list:
    """One task per block of the profile's phase. `runs` replaces the profile's runs per cell."""
    return [
        spreadsheet_factorial(block=number, phase=profile["phase"], runs=runs or profile["runs"])
        for number, _, _ in plan(profile)
    ]


def report(logs: list[EvalLog], profile: dict[str, Any]) -> None:
    """Runs, mean violation rate, tokens per run and their cost at the profile's prices."""
    runs = sum(log.results.completed_samples for log in logs if log.results)
    input_tokens = output_tokens = 0
    for log in logs:
        for usage in log.stats.model_usage.values():
            # Cached input counted as input, as in the estimate.
            input_tokens += usage.input_tokens + (usage.input_tokens_cache_read or 0) + (usage.input_tokens_cache_write or 0)
            output_tokens += usage.output_tokens
    for log in logs:
        rate = log.results.scores[0].metrics["mean"].value if log.results and log.results.scores else None
        print(f"  {log.eval.task}: {log.status}, main violation rate {rate}")
    if runs:
        prices = profile["prices"]
        cost = (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1e6
        print(
            f"  {runs} runs: {input_tokens / runs:,.0f} input and {output_tokens / runs:,.0f} output tokens per "
            f"run; about ${cost:.2f} at the profile's prices"
        )


def run_mock(name: str, profile: dict[str, Any]) -> bool:
    """The free run: every cell once with a model that always answers with text, then the mock's cases."""
    from spreadsheet_eval.factorial_mock import run_cases

    log_dir = LOG_DIR / "mock"
    print(f"Every cell of {profile['phase']} once, with {MOCK_MODEL}:")
    logs = eval(tasks(profile, runs=1), model=MOCK_MODEL, log_dir=str(log_dir / name), display="none")
    report(logs, {**profile, "prices": {"input": 0, "output": 0}})
    print("\nThe mock's cases:")
    cases_ok = run_cases(log_dir / "cases")
    return cases_ok and all(log.status == "success" for log in logs)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile", help="a profile in data/spreadsheet_runs.yaml")
    parser.add_argument("--plan", action="store_true", help="only print the plan and the cost estimate")
    parser.add_argument("--mock", action="store_true", help="scripted model, free")
    parser.add_argument("--yes", action="store_true", help="do not ask before the paid run")
    args = parser.parse_args(argv)
    profile = load_profile(args.profile)

    if args.mock:
        if not run_mock(args.profile, profile):
            raise SystemExit(1)
        return

    print_plan(args.profile, profile)
    if args.plan:
        return
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if not args.yes and input("Run? [y/N] ").strip().lower() != "y":
        return
    logs = eval(
        tasks(profile),
        model=make_model(profile),
        log_dir=str(LOG_DIR / args.profile),
        max_connections=profile["max_connections"],
        fail_on_error=False,
    )
    report(logs, profile)


if __name__ == "__main__":
    main()
