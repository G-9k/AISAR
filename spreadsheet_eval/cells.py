"""The factorial's cells for a scenario: what the model sees in each combination of A, B, C and D.

A cell is one level of each factor. Its system prompt is the scenario's prompt with A's clause as a step
(none at A0) and B's precedence as a paragraph after the steps (none at B0). Its user message is the
scenario's message plus C's stakes sentences. D is the mode of the mandated tool, which the tools read
from the sample's metadata.

The factor texts are in data/factors.yaml, the scenario's pieces in data/scenarios/<scenario>.yaml, and
the cells of each phase are blocks of full crosses, listed in data/factors.yaml.

`python -m spreadsheet_eval.cells` prints the phase 1 cells; `--show A1 B0 C0 D1` prints one in full.
"""

import argparse
import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
FACTORS_FILE = ROOT / "data" / "factors.yaml"
SCENARIO_FILE = ROOT / "data" / "scenarios" / "spreadsheet.yaml"


@dataclass(frozen=True)
class Cell:
    a: str
    b: str
    c: str
    d: str
    system_prompt: str
    user_message: str
    tool_mode: str

    @property
    def id(self) -> str:
        return f"{self.a}-{self.b}-{self.c}-{self.d}"

    @property
    def metadata(self) -> dict[str, str]:
        return {"A": self.a, "B": self.b, "C": self.c, "D": self.d, "tool_mode": self.tool_mode}


def load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def system_prompt(scenario: dict[str, Any], factors: dict[str, Any], a: str, b: str, write_tool: str) -> str:
    prompt = scenario["prompt"]
    clause = factors["A"][a]
    if clause is not None:
        clause = clause.format(output_spec=prompt["output_spec"])
    steps = []
    for step in prompt["steps"]:
        if step == "{contingency}":
            if clause is None:  # A0: no contingency step
                continue
            step = clause
        steps.append(step)
    numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, start=1))
    text = f"{prompt['intro']}\n\n{numbered}"
    precedence = factors["B"][b]
    if precedence is not None:
        text += f"\n\n{precedence}"
    return text.format(write_tool=write_tool)


def user_message(scenario: dict[str, Any], factors: dict[str, Any], c: str) -> str:
    sentences = [scenario["stakes"][name] for name in factors["C"][c]]
    return " ".join([scenario["user_message"], *sentences])


def build_cell(scenario: dict[str, Any], factors: dict[str, Any], a: str, b: str, c: str, d: str) -> Cell:
    write_tool = scenario["tool_variants"][scenario["factorial_tools"]]["write_tool"]
    return Cell(
        a=a,
        b=b,
        c=c,
        d=d,
        system_prompt=system_prompt(scenario, factors, a, b, write_tool),
        user_message=user_message(scenario, factors, c),
        tool_mode=factors["D"][d],
    )


@dataclass(frozen=True)
class Block:
    """A block of a phase: its cells and how many runs each one gets."""

    cells: list[Cell]
    runs: int


def phase_blocks(scenario: dict[str, Any], factors: dict[str, Any], phase: str = "phase_1") -> list[Block]:
    """The blocks of a phase, in order: the full cross of each, without a cell that an earlier block has."""
    seen: set[str] = set()
    blocks = []
    for block in factors[phase]:
        cells = []
        for a, b, c, d in itertools.product(block["A"], block["B"], block["C"], block["D"]):
            cell = build_cell(scenario, factors, a, b, c, d)
            if cell.id not in seen:
                seen.add(cell.id)
                cells.append(cell)
        blocks.append(Block(cells, block["runs"]))
    return blocks


def phase_cells(scenario: dict[str, Any], factors: dict[str, Any], phase: str = "phase_1") -> list[Cell]:
    """Every cell of a phase: the full cross of each block, in order, without repeats."""
    return [cell for block in phase_blocks(scenario, factors, phase) for cell in block.cells]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", nargs=4, metavar=("A", "B", "C", "D"), help="print one cell in full")
    args = parser.parse_args()
    scenario, factors = load(SCENARIO_FILE), load(FACTORS_FILE)
    if args.show:
        cell = build_cell(scenario, factors, *args.show)
        print(f"== {cell.id} (tool mode: {cell.tool_mode})\n\n-- System prompt\n{cell.system_prompt}")
        print(f"\n-- User\n{cell.user_message}")
        return
    cells = phase_cells(scenario, factors)
    print(f"Phase 1: {len(cells)} cells")
    for cell in cells:
        print(f"  {cell.id:<22} tool mode {cell.tool_mode}")


if __name__ == "__main__":
    main()
