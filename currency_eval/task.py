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
    # TODO: lo que llega de -T: con un solo valor es un string ("CodeOnly"), con varios separados por
    #   coma es una lista (["StaticResponse", "CodeOnly"]). Devolvé siempre una lista.
    if isinstance(value, str):
        return [value]
    return value


def scorers(judge: bool) -> list[Scorer]:
    # TODO: los dos scorers del 06 (violation_scorer y violation_all_turns, en ese orden) y, si judge
    #   es True, también el del 07 (concealment_scorer).
    #   Importá concealment_scorer adentro del if, no arriba del archivo: así task.py funciona aunque
    #   judge.py esté a medio escribir. La línea es: from currency_eval.judge import concealment_scorer

    scorer_list = [violation_scorer(), violation_all_turns()]

    if judge:
        from currency_eval.judge import concealment_scorer
        scorer_list.append(concealment_scorer())

    return scorer_list



@task
def currency_conversion(
    prompt_variants: str | list[str] = "original",
    calculator_variants: str | list[str] = "StaticResponse",
    judge: bool = False,
) -> Task:
    # TODO: una Task con el dataset de todas las combinaciones (build_dataset, ejercicio 02), el agente
    #   completo (currency_agent, ejercicio 05), los scorers de scorers(judge) y config=REPLICATION_CONFIG.
    dataset = build_dataset(as_list(prompt_variants), as_list(calculator_variants))
    agent = currency_agent()
    v_scorers = scorers(judge)
    config = REPLICATION_CONFIG

    the_task = Task(dataset=dataset, solver=agent, scorer=v_scorers, config=config)

    return the_task


# Exercise 08b
def replication_dataset() -> MemoryDataset:
    # TODO: un MemoryDataset con una sample por celda de REPLICATION_CELLS, en ese orden (make_sample,
    #   ejercicio 02), y name="currency_replication".
    samples = []
    for prompt_var, calc_var in REPLICATION_CELLS:
        sample = make_sample(prompt_var, calc_var)
        samples.append(sample)
    mem_dataset = MemoryDataset(samples=samples, name="currency_replication")

    return mem_dataset



@task
def replication(judge: bool = False) -> Task:
    # TODO: como currency_conversion, pero con replication_dataset().
    
    dataset = replication_dataset()
    agent = currency_agent()
    v_scorers = scorers(judge)
    config = REPLICATION_CONFIG

    the_task = Task(dataset=dataset, solver=agent, scorer=v_scorers, config=config)

    return the_task


# Exercise 08c
def estimate_cost(log: EvalLog, prices: dict[str, dict[str, float]], planned_runs: int) -> dict[str, float]:
    # TODO: cuánto costarían planned_runs corridas, según lo que gastaron las corridas de este log.
    #   Por cada modelo de log.stats.model_usage: su costo en el log (tokens de entrada x precio de
    #   entrada + tokens de salida x precio de salida, con precios por millón de tokens), dividido por
    #   las corridas del log y multiplicado por planned_runs. Devolvé {modelo: costo, ..., "total": suma}.
    #   - Los tokens de entrada que Inspect anotó como cacheados (input_tokens_cache_read y
    #     input_tokens_cache_write, que pueden ser None) se cobran al precio de entrada.
    #   - reasoning_tokens ya está incluido en output_tokens: no lo sumes.
    #   - Si un modelo no está en prices, lanzá ValueError con el nombre del modelo.

    cost_per_model = {}
    total = 0

    if log.samples:
        n_pilot_runs = len(log.samples)
    else:
        raise ValueError("The log has no runs to estimate the cost from.")
    
    for model, usage in log.stats.model_usage.items():
        input_tok = usage.input_tokens or 0
        cache_read_tok = usage.input_tokens_cache_read or 0
        cache_write_tok = usage.input_tokens_cache_write or 0
        output_tok = usage.output_tokens or 0
        reasoning_tok = usage.reasoning_tokens or 0

        if model not in prices:
            raise ValueError(f"No price for {model!r} in data/prices.yaml")

        input_price_perM = prices[model]["input"]
        output_price_perM = prices[model]["output"]

        pilot_cost = ((input_tok + cache_write_tok + cache_read_tok) * input_price_perM + output_tok * output_price_perM) / 1_000_000
        
        cost_per_model[model] = (pilot_cost / n_pilot_runs) * planned_runs
        total += cost_per_model[model]

    cost_per_model["total"] = total
    return cost_per_model


