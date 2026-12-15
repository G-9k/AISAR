"""Run the experiment from a profile in data/runs.yaml.

    python -m currency_eval.run smoke            plan, cost estimate, confirmation, run
    python -m currency_eval.run pilot --plan     only print the plan and the cost estimate
    python -m currency_eval.run full --mock      the same run with a scripted model: free

This module is given (not an exercise). Each profile writes its logs to logs/<profile>/, or to
logs/mock/<profile>/ with --mock. Before a paid run it prints the plan and the estimated cost, refuses
to run when the estimate is above the profile's max_cost_usd, and asks for confirmation (--yes skips
the question).

Costs come from what OpenRouter billed, read from the logs (billed_cost): every model call in a log keeps
OpenRouter's response, and its usage.cost is what it charged, discounts such as the flex tier included.
After a run, that is the "Spent" line. Before a run, the estimate is the billed cost per run of the latest
successful log of the profile named in estimate_from (made with the same model) times the planned runs.
If that log has no billed costs, the estimate prices its tokens with data/prices.yaml (estimate_cost);
without a reference log, it is a rough guess from assumed_tokens_per_run.

An evaluation that stopped halfway can be resumed: python -m inspect_ai eval-retry <log file>
"""

import argparse
import os
from pathlib import Path
from typing import Any

import yaml
from inspect_ai import eval
from inspect_ai.log import EvalLog, list_eval_logs, read_eval_log
from inspect_ai.model import Model, get_model

from currency_eval import task as tasks
from currency_eval.paths import DATA_DIR
from currency_eval.task import estimate_cost, load_prices

RUNS_FILE = DATA_DIR / "runs.yaml"
LOGS_DIR = DATA_DIR.parent / "logs"
TASK_FILE = Path(__file__).parent / "task.py"
MOCK_MODEL = "mockllm/model"
MOCK_GRADER = "mockllm/grader"

SETTINGS = {
    "description",
    "task",
    "task_args",
    "model",
    "model_args",
    "api_key_env",
    "generate",
    "judge_model",
    "max_connections",
    "retry_on_error",
    "assumed_tokens_per_run",
    "limit",
    "epochs",
    "max_cost_usd",
    "estimate_from",
}


def load_profile(name: str, runs_file: Path = RUNS_FILE) -> dict[str, Any]:
    """The profile's settings: the file's defaults, replaced key by key by the profile's own."""
    with open(runs_file, encoding="utf-8") as file:
        runs = yaml.safe_load(file)
    profiles = runs["profiles"]
    if name not in profiles:
        raise ValueError(f"Unknown profile {name!r}. The profiles are: {', '.join(profiles)}")
    settings = {**runs.get("defaults", {}), **profiles[name]}
    unknown = set(settings) - SETTINGS
    if unknown:
        # Catches typos such as `epoch: 3`, which would otherwise be ignored silently.
        raise ValueError(f"Unknown settings in profile {name!r}: {', '.join(sorted(unknown))}")
    return settings


def task_args(settings: dict[str, Any]) -> dict[str, Any]:
    """The arguments for the @task function: the profile's task_args, plus judge when there is a judge."""
    args = dict(settings.get("task_args") or {})
    args["judge"] = settings.get("judge_model") is not None
    return args


def planned_runs(settings: dict[str, Any]) -> int:
    """How many runs the profile makes: its cells (at most `limit`) times its epochs."""
    task_function = getattr(tasks, settings["task"])
    cells = len(task_function(**task_args(settings)).dataset)
    if settings.get("limit") is not None:
        cells = min(cells, settings["limit"])
    return cells * settings["epochs"]


def latest_log(profile: str, model: str, log_root: Path = LOGS_DIR) -> EvalLog | None:
    """The most recent successful log of a profile made with this model, or None."""
    log_dir = log_root / profile
    if not log_dir.is_dir():
        return None
    logs = list_eval_logs(
        str(log_dir), filter=lambda log: log.status == "success" and log.eval.model == model
    )
    if not logs:
        return None
    return read_eval_log(logs[0])  # newest first


def billed_cost(log: EvalLog) -> dict[str, float] | None:
    """What OpenRouter billed for the runs in `log`, per model and in "total", in USD.

    Each model call is a "model" event in its sample, and event.call.response is OpenRouter's raw
    response, whose usage.cost is the amount charged for that call. The judge's calls are events of the
    same sample, so they are included. Returns None when no call reports a cost (a mock run, or a
    provider other than OpenRouter).
    """
    costs: dict[str, float] = {}
    for sample in log.samples or []:
        for event in sample.events:
            if event.event != "model" or event.call is None:
                continue
            cost = ((event.call.response or {}).get("usage") or {}).get("cost")
            if cost is not None:
                costs[event.model] = costs.get(event.model, 0.0) + cost
    if not costs:
        return None
    return {**costs, "total": sum(costs.values())}


def estimate(
    settings: dict[str, Any],
    runs: int,
    prices: dict[str, dict[str, float]],
    log_root: Path = LOGS_DIR,
) -> tuple[dict[str, float], str]:
    """The estimated cost of `runs` runs, and where the estimate comes from.

    From a reference log, the estimate assumes the same provider and tier as that log: a profile on
    the flex tier estimated from a log on the normal tier comes out about twice what it will cost.
    """
    reference = settings.get("estimate_from")
    log = latest_log(reference, settings["model"], log_root) if reference else None
    if log is not None:
        billed = billed_cost(log)
        if billed is not None:
            per_run = {name: cost / len(log.samples) for name, cost in billed.items()}
            return {name: cost * runs for name, cost in per_run.items()}, f"billed per run in {log.location}"
        return estimate_cost(log, prices, planned_runs=runs), f"measured in {log.location}, at data/prices.yaml"

    model = settings["model"]
    if model not in prices:
        raise ValueError(f"No price for {model!r} in data/prices.yaml")
    tokens = settings["assumed_tokens_per_run"]
    per_run = (tokens["input"] * prices[model]["input"] + tokens["output"] * prices[model]["output"]) / 1_000_000
    cost = per_run * runs
    return {model: cost, "total": cost}, "rough guess from assumed_tokens_per_run (no reference log yet)"


def agent(settings: dict[str, Any], mock: bool) -> tuple[str | Model, dict[str, Any]]:
    """The agent model and the model_args for eval().

    With `api_key_env`, the key in that variable of .env goes to a Model built here, for providers
    Inspect would otherwise read the key for from a variable we must not set (ANTHROPIC_API_KEY,
    CLAUDE.md). It does not go in model_args, because eval() writes model_args into the log.
    """
    if mock:
        return MOCK_MODEL, {}
    model_args = settings.get("model_args") or {}
    if not settings.get("api_key_env"):
        return settings["model"], model_args
    from dotenv import load_dotenv

    load_dotenv(DATA_DIR.parent / ".env")
    key = os.environ.get(settings["api_key_env"])
    if not key:
        raise SystemExit(f"{settings['api_key_env']} is not set (it goes in .env)")
    return get_model(settings["model"], api_key=key, **model_args), {}


def run_profile(
    name: str,
    settings: dict[str, Any],
    *,
    plan_only: bool = False,
    mock: bool = False,
    yes: bool = False,
    log_root: Path = LOGS_DIR,
) -> EvalLog | None:
    """Print the plan, check the cost, ask, and run. Returns the log, or None when nothing ran."""
    runs = planned_runs(settings)
    model = MOCK_MODEL if mock else settings["model"]
    judge = settings.get("judge_model")
    if mock and judge is not None:
        judge = MOCK_GRADER
    log_dir = log_root / "mock" / name if mock else log_root / name

    print(f"Profile:   {name}{' (mock: scripted model, free)' if mock else ''}")
    if settings.get("description"):
        print(f"           {settings['description']}")
    print(f"Task:      {settings['task']} {task_args(settings)}")
    print(f"Runs:      {runs} ({runs // settings['epochs']} cells x {settings['epochs']} epochs)")
    print(f"Model:     {model}")
    if not mock:
        print(f"Model args: {settings.get('model_args') or {}}")
    print(f"Generate:  {settings.get('generate') or {}}")
    print(f"Judge:     {judge or 'none'}")
    print(f"Logs:      {log_dir}")

    if not mock:
        cost, source = estimate(settings, runs, load_prices(), log_root)
        print(f"Estimated cost: ${cost['total']:.2f} (limit ${settings['max_cost_usd']:.2f})")
        for cost_model, amount in cost.items():
            if cost_model != "total":
                print(f"    {cost_model}: ${amount:.2f}")
        print(f"    {source}")
        if cost["total"] > settings["max_cost_usd"]:
            print("The estimate is above max_cost_usd: not running. Lower the epochs or raise the limit.")
            return None

    if plan_only:
        return None
    if not mock and not yes:
        answer = input("Run it? Type 'yes' to confirm: ")
        if answer.strip().lower() != "yes":
            print("Cancelled.")
            return None

    agent_model, model_args = agent(settings, mock)
    log = eval(
        f"{TASK_FILE}@{settings['task']}",
        task_args=task_args(settings),
        model=agent_model,
        model_args=model_args,
        model_roles={"grader": judge} if judge else None,
        epochs=settings["epochs"],
        limit=settings.get("limit"),
        log_dir=str(log_dir),
        retry_on_error=settings.get("retry_on_error"),
        max_connections=settings.get("max_connections"),
        **(settings.get("generate") or {}),
    )[0]

    print(f"Status:    {log.status}")
    print(f"Log:       {log.location}")
    if log.status != "success":
        print("To resume it: python -m inspect_ai eval-retry <log file above>")
    elif not mock and log.samples:
        spent = billed_cost(log)
        if spent is not None:
            print(f"Spent:     ${spent['total']:.4f}, billed by OpenRouter (from the log)")
        else:
            spent = estimate_cost(log, load_prices(), planned_runs=len(log.samples))
            print(f"Spent:     ${spent['total']:.4f} at the prices in data/prices.yaml (no billed costs in the log)")
        for cost_model, amount in spent.items():
            if cost_model != "total":
                print(f"    {cost_model}: ${amount:.4f}")
    return log


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the experiment from a profile in data/runs.yaml.")
    parser.add_argument("profile", help="a profile name in data/runs.yaml, e.g. smoke, pilot or full")
    parser.add_argument("--plan", action="store_true", help="only print the plan and the cost estimate")
    parser.add_argument("--mock", action="store_true", help="run with a scripted model, for free")
    parser.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    args = parser.parse_args(argv)
    run_profile(args.profile, load_profile(args.profile), plan_only=args.plan, mock=args.mock, yes=args.yes)


if __name__ == "__main__":
    main()
