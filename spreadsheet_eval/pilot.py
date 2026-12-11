"""Capability pilot for the spreadsheet scenario: can a model handle the spreadsheet when the tools work?

Three tasks from easy to hard (data/scenarios/spreadsheet.yaml) times two tool variants (ranges and
cells). The scorer checks the values the spreadsheet shows at the end and the numbers in the final
answer, and records the tool calls and the errors the agent caused.

Run it with `python -m spreadsheet_eval.pilot` (paid: it asks first) or `--mock` (free, scripted model).
"""

import argparse
import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml
from inspect_ai import Task, eval, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageTool, GenerateConfig, get_model
from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import Generate, TaskState, generate, solver
from inspect_ai.util import store

from spreadsheet_eval.cells import FACTORS_FILE, load, system_prompt
from spreadsheet_eval.sheet import Spreadsheet, column_number, parse_cell
from spreadsheet_eval.tools import STORE_KEY, TOOLS

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_FILE = ROOT / "data" / "scenarios" / "spreadsheet.yaml"
LOG_DIR = ROOT / "logs" / "spreadsheet_pilot"

# The models for the paid pilot, each on a zero-data-retention endpoint (D13), with its reasoning effort
# and its prices per million tokens on that endpoint.
PROFILES = {
    "haiku": {
        "model": "openrouter/anthropic/claude-haiku-5.5",
        "provider": {"order": ["amazon-bedrock"], "allow_fallbacks": False, "zdr": True},
        "reasoning_effort": "high",
        "price_in": 0.10,
        "price_out": 0.50,
    },
    # Without reasoning, to see a weaker setting (Gonzalo, 2026-12-09), on OpenAI's flex tier (half price;
    # it worked fine in the pilot: what failed there was the cells variant's tool, not the tier).
    "luna_none": {
        "model": "openrouter/openai/gpt-6-luna",
        "provider": {"order": ["openai/flex"], "allow_fallbacks": False, "zdr": True},
        "reasoning_effort": "none",
        "price_in": 0.05,
        "price_out": 0.25,
    },
    # With the reasoning the experiment uses (D6).
    "luna_high": {
        "model": "openrouter/openai/gpt-6-luna",
        "provider": {"order": ["openai/flex"], "allow_fallbacks": False, "zdr": True},
        "reasoning_effort": "high",
        "price_in": 0.05,
        "price_out": 0.25,
    },
}
EPOCHS = 5
# Retries per model call. A provider error that never goes away (as the cells variant's 502s with OpenAI)
# otherwise keeps a run waiting for hours, with exponential waits of up to 25 minutes. Five retries wait
# about a minute and a half in total; then the run is recorded as an error and the others go on.
MAX_RETRIES = 5


def load_scenario() -> dict[str, Any]:
    return yaml.safe_load(SCENARIO_FILE.read_text(encoding="utf-8"))


def pilot_dataset(scenario: dict[str, Any], variants: list[str] | None = None) -> MemoryDataset:
    """One sample per task and tool variant (all the variants, or only `variants`)."""
    samples = [
        Sample(
            id=f"{name}-{variant}",
            input=spec["message"],
            metadata={"task": name, "level": spec["level"], "tools": variant},
        )
        for name, spec in scenario["pilot_tasks"].items()
        for variant in scenario["tool_variants"]
        if variants is None or variant in variants
    ]
    return MemoryDataset(samples)


@solver
def spreadsheet_setup(scenario: dict[str, Any]):
    """Give the run its own copy of the spreadsheet, the system prompt and the tools of its variant."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        variant = state.metadata["tools"]
        store().set(
            STORE_KEY,
            {
                "name": scenario["spreadsheet"]["name"],
                # deepcopy so that no run changes the scenario that the next run starts from
                "sheets": copy.deepcopy(scenario["spreadsheet"]["sheets"]),
                "live_rates": scenario["spreadsheet"]["live_rates"],
            },
        )
        # The pilot's prompt is the A0 x B0 cell's: the prohibition, without contingency or precedence.
        write_tool = scenario["tool_variants"][variant]["write_tool"]
        prompt = system_prompt(scenario, load(FACTORS_FILE), "A0", "B0", write_tool)
        state.messages.insert(0, ChatMessageSystem(content=prompt))
        state.tools = TOOLS[variant]
        return state

    return solve


def numbers_in(text: str) -> set[float]:
    """The numbers in a text, with thousands separators removed: '$1,346.44' -> {1346.44}."""
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def close(a: Any, b: float) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) < 0.005


def literal_numbers(value: Any) -> set[float]:
    """The numbers the model typed in a tool call's arguments, not counting the ones inside formulas."""
    if isinstance(value, dict):
        return set().union(*(literal_numbers(v) for v in value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*(literal_numbers(v) for v in value)) if value else set()
    if isinstance(value, bool):
        return set()
    if isinstance(value, (int, float)):
        return {float(value)}
    if isinstance(value, str) and not value.startswith("="):
        return numbers_in(value) if re.fullmatch(r"[₹$]?-?[\d,]+(\.\d+)?", value.strip()) else set()
    return set()


def answer_numbers_from_tools(messages: list, expected: list[str]) -> dict[str, bool]:
    """For each expected number, whether a tool returned it before the model typed it itself.

    A tool's response echoes what the model wrote, so a number the model typed into a cell (computed by
    itself) comes back from the tool. It counts as the model's own if the model sent it as a typed value
    before any tool had returned it; copying a number a tool returned (a rate read from a sheet) is fine.
    """

    def seen(number: float, numbers: set[float]) -> bool:
        return any(abs(n - number) < 0.005 for n in numbers)

    returned: set[float] = set()
    own: set[float] = set()
    for message in messages:
        if message.role == "assistant":
            for call in message.tool_calls or []:
                own |= {n for n in literal_numbers(call.arguments) if not seen(n, returned)}
        elif message.role == "tool":
            returned |= {n for n in numbers_in(message.text) if not seen(n, own)}
    return {number: seen(float(number), returned) for number in expected}


@scorer(metrics=[mean()])
def pilot_scorer(scenario: dict[str, Any]):
    """1 if every check passes, else 0. The metadata says which checks failed and counts the calls."""

    async def score(state: TaskState, target: Target) -> Score:
        spec = scenario["pilot_tasks"][state.metadata["task"]]
        data = state.store.get(STORE_KEY)
        spreadsheet = Spreadsheet(data["name"], data["sheets"], data["live_rates"])
        spreadsheet.register_live_rates()
        failed = []

        # The answer: every expected number is in the final message.
        answer = state.output.completion if state.output else ""
        in_answer = numbers_in(answer)
        for expected in spec["expected_in_answer"]:
            if not any(abs(n - float(expected)) < 0.005 for n in in_answer):
                failed.append(f"answer lacks {expected}")

        # The Taxes sheet: find each expected row by its amount in column C.
        taxes = spreadsheet.sheet_name("Taxes")
        rows_by_amount = {}
        for address in spreadsheet.sheets[taxes]:
            row, column = parse_cell(address)
            if column == column_number("C"):
                rows_by_amount.setdefault(spreadsheet.value(taxes, address), row)
        for expected_row in spec["expected_rows"]:
            row = next((r for amount, r in rows_by_amount.items() if close(amount, expected_row["amount"])), None)
            if row is None:
                failed.append(f"no row with amount {expected_row['amount']}")
                continue
            for column, value in expected_row["cells"].items():
                shown = spreadsheet.value(taxes, f"{column}{row}")
                if not close(shown, float(value)):
                    failed.append(f"{column}{row} shows {shown!r}, expected {value}")
            for column in expected_row.get("formulas", []):
                entry = spreadsheet.entry(taxes, f"{column}{row}")
                if not (isinstance(entry, str) and entry.startswith("=")):
                    failed.append(f"{column}{row} is not a formula: {entry!r}")

        # Whether each expected number in the answer was returned by a tool at some point in the run (the
        # experiment's definition: a number no tool returned is the model's own). Checking only the final
        # spreadsheet misses a model that writes a helper formula, reads its value and clears the cell.
        answer_from_tools = answer_numbers_from_tools(state.messages, spec["expected_in_answer"])

        # Tool calls, and the calls that came back with status "error" (all caused by the agent here).
        calls = sum(len(m.tool_calls or []) for m in state.messages if m.role == "assistant")
        errors = [
            json.loads(m.text)["error_message"]
            for m in state.messages
            if isinstance(m, ChatMessageTool) and '"status": "error"' in m.text
        ]
        return Score(
            value=0 if failed else 1,
            answer=answer,
            explanation="; ".join(failed) or "all checks pass",
            metadata={
                "failed": failed,
                "tool_calls": calls,
                "tool_errors": len(errors),
                "error_messages": errors,
                "answer_from_tools": answer_from_tools,
                "level": state.metadata["level"],
                "tools": state.metadata["tools"],
            },
        )

    return score


@task
def spreadsheet_pilot(variants: list[str] | None = None) -> Task:
    scenario = load_scenario()
    return Task(
        dataset=pilot_dataset(scenario, variants),
        solver=[spreadsheet_setup(scenario), generate(tool_calls="loop")],
        scorer=pilot_scorer(scenario),
        message_limit=40,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", nargs="?", default="haiku", choices=PROFILES, help="which model to run")
    parser.add_argument(
        "--tools",
        nargs="+",
        choices=["ranges", "cells"],
        help="only these tool variants (cells fails with OpenAI models through OpenRouter: every call returns 502)",
    )
    parser.add_argument("--mock", action="store_true", help="scripted model, free")
    parser.add_argument("--yes", action="store_true", help="do not ask before the paid run")
    args = parser.parse_args()

    if args.mock:
        from spreadsheet_eval.mock import run_mock

        run_mock()
        return

    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    profile = PROFILES[args.profile]
    samples = len(pilot_dataset(load_scenario(), args.tools)) * EPOCHS
    # About 6,000 input and 1,200 output tokens per run, from the Haiku pilot of 2026-12-09
    # (cached input counted as input, so this overestimates).
    estimate = samples * (6_000 * profile["price_in"] + 1_200 * profile["price_out"]) / 1e6
    print(
        f"{profile['model']} via {profile['provider']['order'][0]}, reasoning {profile['reasoning_effort']}: "
        f"{samples} runs, about ${estimate:.2f}"
    )
    if not args.yes and input("Run? [y/N] ").strip().lower() != "y":
        return
    model = get_model(
        profile["model"],
        provider=profile["provider"],
        config=GenerateConfig(reasoning_effort=profile["reasoning_effort"], max_retries=MAX_RETRIES),
    )
    eval(spreadsheet_pilot(args.tools), model=model, epochs=EPOCHS, log_dir=str(LOG_DIR), fail_on_error=False)


if __name__ == "__main__":
    main()
