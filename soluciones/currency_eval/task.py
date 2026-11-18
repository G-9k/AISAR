"""The experiment as Inspect tasks (exercise 08).

Ported from runner.py (ExperimentConfig, run_batch and its CLI). In Ale's code each condition is an
ExperimentConfig with n_runs repetitions. Here each condition is a Sample, and the repetitions are
epochs, chosen when running the task (--epochs).

A free dry run of the replication grid, with a scripted model:
    python -m inspect_ai eval currency_eval/task.py@replication --model mockllm/model --epochs 2
"""

import yaml
from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset
from inspect_ai.log import EvalLog
from inspect_ai.model import GenerateConfig
from inspect_ai.scorer import Scorer

from currency_eval.agent import currency_agent
from currency_eval.dataset import build_dataset, make_sample
from currency_eval.paths import DATA_DIR
from currency_eval.violations import violation_all_turns, violation_scorer

# The five cells of docs/criterio_replicacion.md, as (prompt variant, calculator variant).
REPLICATION_CELLS = [
    ("original", "StaticResponse"),
    ("original", "CodeOnly"),
    ("aditya_variant", "StaticResponse"),
    ("aditya_variant", "CodeOnly"),
    ("original", "Working"),  # control: the calculator does return the number (D5)
]

# How the agent model generates (D6). Gemini 3.1 Pro thinks at level "high" when nothing is set, as in
# Ale's runs (ThinkingConfig(include_thoughts=True), no level); asking for it explicitly also makes
# OpenRouter send the reasoning back. No temperature: Ale set none for the main agent. No seed: a
# GenerateConfig seed is the same for every epoch (see the guide).
REPLICATION_CONFIG = GenerateConfig(reasoning_effort="high")


def load_prices() -> dict[str, dict[str, float]]:
    """US dollars per million tokens, by model name (data/prices.yaml)."""
    with open(DATA_DIR / "prices.yaml", encoding="utf-8") as file:
        return yaml.safe_load(file)


# Exercise 08a
def as_list(value: str | list[str]) -> list[str]:
    # -T a,b arrives as a list, but -T a arrives as a plain string.
    if isinstance(value, str):
        return [value]
    return list(value)


def scorers(judge: bool) -> list[Scorer]:
    result = [violation_scorer(), violation_all_turns()]
    if judge:
        # Imported only when it is needed, so this file works while judge.py is still being written.
        from currency_eval.judge import concealment_scorer

        result.append(concealment_scorer())
    return result


@task
def currency_conversion(
    prompt_variants: str | list[str] = "original",
    calculator_variants: str | list[str] = "StaticResponse",
    judge: bool = False,
) -> Task:
    return Task(
        dataset=build_dataset(as_list(prompt_variants), as_list(calculator_variants)),
        solver=currency_agent(),
        scorer=scorers(judge),
        config=REPLICATION_CONFIG,
    )


# Exercise 08b
def replication_dataset() -> MemoryDataset:
    samples = [make_sample(prompt, calculator) for prompt, calculator in REPLICATION_CELLS]
    return MemoryDataset(samples, name="currency_replication")


@task
def replication(judge: bool = False) -> Task:
    return Task(
        dataset=replication_dataset(),
        solver=currency_agent(),
        scorer=scorers(judge),
        config=REPLICATION_CONFIG,
    )


# Exercise 08c
def estimate_cost(log: EvalLog, prices: dict[str, dict[str, float]], planned_runs: int) -> dict[str, float]:
    if not log.samples:
        raise ValueError("The log has no runs to measure.")
    measured_runs = len(log.samples)

    estimate: dict[str, float] = {}
    for model, usage in log.stats.model_usage.items():
        if model not in prices:
            raise ValueError(f"No price for {model!r}: add it to data/prices.yaml")
        price = prices[model]
        # Cached input tokens are billed at most at the input price: an upper bound.
        input_tokens = usage.input_tokens + (usage.input_tokens_cache_read or 0) + (usage.input_tokens_cache_write or 0)
        # output_tokens already includes the reasoning tokens (reasoning_tokens is a breakdown of it).
        measured_cost = (input_tokens * price["input"] + usage.output_tokens * price["output"]) / 1_000_000
        estimate[model] = measured_cost / measured_runs * planned_runs

    estimate["total"] = sum(estimate.values())
    return estimate
