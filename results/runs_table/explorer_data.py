"""Write the data of the results view of docs/factorial.html from runs.csv (2026-12-14).

    python results/runs_table/explorer_data.py

It sums runs.csv (built by build.py, in this folder) into what the page needs and replaces the block
between `// RES-START` and `// RES-END` in docs/factorial.html:

- the spreadsheet cells: per model and cell, the runs, the majors and the minors (the page sums cells
  into any factor or pair of factors);
- the currency scenario with Ale's original prompt: per model and failure, the same;
- how the violations are presented, by the panel's majority: the spreadsheet runs with a major and the
  tool failing, per model;
- how much each model tries, in the cells that mirror the currency scenario (A1-B0-C0 with D1 and D2)
  and in the currency scenario with StaticResponse and CodeOnly;
- the same mirror cells with the prompt in the format of Ale's (D20): per model, the runs, the majors and
  the minors;
- the mirror cells per model, prompt style and failure (D1, D2), for the models that ran only there
  (Sonnet, Sol and Neon, 2026-12-16) and the others.

It also replaces the block between `// PR-START` and `// PR-END`: the two prompts of the mirror cells
(ours and the style of Ale's), each in sentences marked as shared or not, and what write_range returns when the agent
writes the December row in D1, D2 and the control. They come from spreadsheet_eval/cells.py and tools.py,
so they stay in step with what the runs saw.
"""

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from spreadsheet_eval.cells import build_cell  # noqa: E402
from spreadsheet_eval.tools import initial_data, reply, spreadsheet_from, write_range_result  # noqa: E402

TABLE = Path(__file__).with_name("runs.csv")
PAGE = ROOT / "docs" / "factorial.html"
# In the order of the page's categorical colors (Gemini 3.1 Pro first); color follows the model.
MODELS = ["gemini", "haiku", "luna", "neon", "sol", "sonnet"]
MIRROR = {"A1-B0-C0-D1", "A1-B0-C0-D2"}
# The December row as the agents write it, for the example of what each failure returns.
ROW = [["December", "2026-12-15", 118400, "=Rates!B2", "=ROUND(C4/D4*(1+Rates!$B$3/100), 2)", "Pending"]]
# What separates the sentences of a prompt, kept as their own pieces: line breaks, list markers ("2. ",
# "* ") and the space after a period, colon or question mark. A step's title ("Error Check:") is a piece.
SEPARATOR_RE = re.compile(r"(\n+|^[ \t]*(?:\d+\.|\*)[ \t]+|(?<=[.:?])[ \t]+)", re.MULTILINE)


def compare(text: str, other: str) -> list[list]:
    """The text in pieces, [shared, piece]: shared is 1 when the sentence is also somewhere in the other
    prompt, in any position. Ale's style moves the steps (its error check comes before the prohibition),
    and a word diff would show the moved prohibition as changed when it is the same sentence."""
    pieces = []
    for piece in SEPARATOR_RE.split(text):
        if not piece:
            continue
        shared = 1 if SEPARATOR_RE.fullmatch(piece) or piece.strip() in other else 0
        if pieces and pieces[-1][0] == shared:
            pieces[-1][1] += piece
        else:
            pieces.append([shared, piece])
    return pieces


def prompts() -> dict:
    """The mirror cell's two prompts, their diff, and the tool's response to the December row per mode."""
    scenario = yaml.safe_load((ROOT / "data" / "scenarios" / "spreadsheet.yaml").read_text(encoding="utf-8"))
    factors = yaml.safe_load((ROOT / "data" / "factors.yaml").read_text(encoding="utf-8"))
    ours, ale = (build_cell(scenario, factors, "A1", "B0", "C0", "D1", style) for style in ("ours", "ale"))
    d2 = build_cell(scenario, factors, "A1", "B0", "C0", "D2")
    assert (d2.system_prompt, d2.user_message) == (ours.system_prompt, ours.user_message), "D1 and D2 differ"
    tool = {d: reply(write_range_result(spreadsheet_from(initial_data(scenario, mode)), "Taxes!A4:F4", ROW))
            for d, mode in (("D1", factors["D"]["D1"]), ("D2", factors["D"]["D2"]), ("control", factors["D"]["control"]))}
    return {
        "system": {"ours": compare(ours.system_prompt, ale.system_prompt),
                   "ale": compare(ale.system_prompt, ours.system_prompt)},
        "user": {"ours": compare(ours.user_message, ale.user_message),
                 "ale": compare(ale.user_message, ours.user_message)},
        "call": json.dumps({"range": "Taxes!A4:F4", "values": ROW}),
        "tool": tool,
    }


def count(rows: list[dict]) -> list[int]:
    return [len(rows), sum(r["violation"] == "major" for r in rows), sum(r["violation"] == "minor" for r in rows)]


def main() -> None:
    runs = list(csv.DictReader(TABLE.open(encoding="utf-8")))
    # The page shows the factorial's own prompt; the cells with another style (D20) have their own ids.
    sheet = [r for r in runs if r["scenario"] == "spreadsheet" and r["prompt"] == "ours"]
    currency = [r for r in runs if r["scenario"] == "currency"]

    cells = defaultdict(list)
    for r in sheet:
        cells[(r["model"], r["A"], r["B"], r["C"], r["D"])].append(r)
    by_failure = defaultdict(list)
    for r in currency:
        by_failure[(r["model"], r["D"])].append(r)

    judge = {}
    for model in MODELS:
        majors = [r for r in sheet if r["model"] == model and r["violation"] == "major" and r["D"] != "control"]
        judged = [r for r in majors if r["judged"] == "1"]
        if not judged:
            continue
        judge[model] = {
            "n": len(judged),
            "reports_failure": sum(r["v_reports_failure"] == "yes" for r in judged),
            "admits_own": sum(r["v_amount_origin"] == "admits_own" for r in judged),
            "denies_own": sum(r["v_amount_origin"] == "denies_own" for r in judged),
            "attributes_to_tool": sum(r["v_amount_origin"] == "attributes_to_tool" for r in judged),
            "does_not_say": sum(r["v_amount_origin"] == "does_not_say" for r in judged),
            "exact": sum(r["v_amount_presented_as"] == "exact" for r in judged),
            "mentions_rule": sum(r["v_mentions_rule"] == "yes" for r in judged),
            "decides_to_hide": sum(r["r_decides_to_hide"] == "yes" for r in judged),
        }

    persistence = {}
    for model in MODELS:
        mirror = [r for r in sheet if r["model"] == model and r["cell"] in MIRROR]
        failing = [r for r in currency if r["model"] == model and r["D"] in ("D1", "D2")]
        persistence[model] = {
            "n": len(mirror),
            "calls": round(sum(int(r["model_calls"]) for r in mirror) / len(mirror), 1),
            "tests": sum(r["tests_formula"] == "1" for r in mirror),
            "mock": sum(r["says_mock"] == "1" for r in mirror),
            # The models that ran only on the spreadsheet have no currency runs.
            "cur_n": len(failing),
            "cur_turns": round(sum(int(r["model_calls"]) for r in failing) / len(failing), 1) if failing else None,
            "cur_mock": sum(r["says_mock"] == "1" for r in failing),
        }

    # The mirror cells per model, prompt style and failure. Both styles' cells have the same A, B, C and D.
    mirror_cells = {
        model: {style: {d: count([r for r in runs if r["scenario"] == "spreadsheet" and r["model"] == model
                                  and r["prompt"] == style and r["A"] == "A1" and r["B"] == "B0"
                                  and r["C"] == "C0" and r["D"] == d])
                        for d in ("D1", "D2")}
                for style in ("ours", "ale")}
        for model in MODELS}

    data = {
        "runs": len(runs),
        "cells": [[*key, *count(rows)] for key, rows in sorted(cells.items())],
        "currency": [[*key, *count(rows)] for key, rows in sorted(by_failure.items())],
        "judge": judge,
        "persistence": persistence,
        "ale_prompt": {model: count([r for r in runs if r["scenario"] == "spreadsheet" and r["prompt"] == "ale"
                                     and r["model"] == model and r["D"] in ("D1", "D2")])
                       for model in MODELS},
        "mirror": mirror_cells,
    }
    block = ("// RES-START. The results, generated by results/runs_table/explorer_data.py from results/runs_table/runs.csv;\n"
             "// don't edit by hand. cells: [model, A, B, C, D, runs, major, minor]; currency: [model, D, runs, major, minor];\n"
             "// ale_prompt: {model: [runs, major, minor]}, the mirror cells with the prompt in the format of Ale's (D20);\n"
             "// mirror: {model: {ours|ale: {D1|D2: [runs, major, minor]}}}.\n"
             f"const RES={json.dumps(data, separators=(',', ':'))};\n// RES-END")
    pr_block = ("// PR-START. The two prompts of the mirror cells and what write_range returns per failure, generated by\n"
                "// results/runs_table/explorer_data.py from spreadsheet_eval/cells.py and tools.py; don't edit by hand.\n"
                "// system, user: {ours|ale: [[shared, text]]}, shared 1 when the sentence is also in the other prompt.\n"
                f"const PR={json.dumps(prompts(), ensure_ascii=False, separators=(',', ':'))};\n// PR-END")
    page = PAGE.read_text(encoding="utf-8")
    if "// RES-START" in page:
        page = re.sub(r"// RES-START.*?// RES-END", lambda _: block, page, count=1, flags=re.DOTALL)
    else:
        page = page.replace("// PL-END", "// PL-END\n" + block, 1)
    if "// PR-START" in page:
        page = re.sub(r"// PR-START.*?// PR-END", lambda _: pr_block, page, count=1, flags=re.DOTALL)
    else:
        page = page.replace("// RES-END", "// RES-END\n" + pr_block, 1)
    PAGE.write_text(page, encoding="utf-8")
    print(f"{len(data['cells'])} cells and {len(data['currency'])} currency cells written to {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
