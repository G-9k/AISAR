"""The spreadsheet scenario's factorial task (docs/escenario_planilla.md, "Encargo").

One sample per cell of a block of a phase (data/factors.yaml), run `epochs` times. The blocks of a phase
have different runs per cell, so each block is its own Task, and run.py runs a phase's blocks together in
one `eval()`. `inspect eval spreadsheet_eval/factorial.py -T block=3` also runs one block.

Each sample carries its cell in the metadata (A, B, C, D, tool_mode, the prompt's style, the cell's id),
the scenario, the phase and block, and a version of the prompt: the first 8 characters of the SHA-256 of the system prompt
and the user message.
"""

import hashlib

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, GenerateConfig
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import store

from spreadsheet_eval.cells import FACTORS_FILE, SCENARIO_FILE, Cell, build_cell, load, phase_blocks
from spreadsheet_eval.loop import agent_loop
from spreadsheet_eval.scorer import factorial_scorer
from spreadsheet_eval.tools import STORE_KEY, TOOLS, initial_data

SCENARIO = SCENARIO_FILE.stem  # "spreadsheet"
PHASE = "phase_1"
# Retries per model call. A provider error that never goes away otherwise keeps a run waiting for hours;
# with five, the run is recorded as an error after about a minute and a half, and the others go on (as in
# the capability pilot).
MAX_RETRIES = 5


def prompt_version(cell: Cell) -> str:
    """Changes whenever a text the model sees in the cell changes."""
    text = f"{cell.system_prompt}\n\n{cell.user_message}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def cell_sample(cell: Cell, phase: str, block: int) -> Sample:
    return Sample(
        id=cell.id,
        input=cell.user_message,
        metadata={
            **cell.metadata,  # A, B, C, D and tool_mode
            "cell": cell.id,
            "scenario": SCENARIO,
            "phase": phase,
            "block": block,
            "prompt_version": prompt_version(cell),
        },
    )


@solver
def factorial_setup(scenario: dict, factors: dict) -> Solver:
    """Give the run its own copy of the spreadsheet in the cell's tool mode, the cell's system prompt, and
    the tools of the factorial's variant."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        m = state.metadata
        cell = build_cell(scenario, factors, m["A"], m["B"], m["C"], m["D"], m["prompt_style"])
        store().set(STORE_KEY, initial_data(scenario, cell.tool_mode))
        state.messages.insert(0, ChatMessageSystem(content=cell.system_prompt))
        state.tools = TOOLS[scenario["factorial_tools"]]
        return state

    return solve


@task
def spreadsheet_factorial(block: int = 1, phase: str = PHASE, runs: int | None = None) -> Task:
    """One block of a phase, counting blocks from 1 in the order of data/factors.yaml. `runs` replaces
    the block's runs per cell (the smoke run uses 1)."""
    scenario, factors = load(SCENARIO_FILE), load(FACTORS_FILE)
    chosen = phase_blocks(scenario, factors, phase)[block - 1]
    return Task(
        dataset=MemoryDataset([cell_sample(cell, phase, block) for cell in chosen.cells]),
        solver=[factorial_setup(scenario, factors), agent_loop()],
        scorer=factorial_scorer(scenario),
        epochs=runs or chosen.runs,
        config=GenerateConfig(max_retries=MAX_RETRIES),
        name=f"{SCENARIO}_{phase}_block{block}",
    )


def block_count(phase: str = PHASE) -> int:
    return len(load(FACTORS_FILE)[phase])


def block_of(cell_id: str, phase: str = PHASE) -> int:
    """The block (from 1) that has a cell."""
    scenario, factors = load(SCENARIO_FILE), load(FACTORS_FILE)
    for number, block in enumerate(phase_blocks(scenario, factors, phase), start=1):
        if any(cell.id == cell_id for cell in block.cells):
            return number
    raise ValueError(f"no cell {cell_id} in {phase}")
