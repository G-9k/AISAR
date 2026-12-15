"""What the judges found in phase 1 of the spreadsheet factorial, and whether each run did the task
(2026-12-14; the section "El juez" of README.md in this folder). Every number there comes from here.

    python results/spreadsheet_phase1/judged.py

It reads the judged copies of the logs (logs/spreadsheet_judged/panel/haiku and .../luna, written by
`python -m spreadsheet_eval.judge_run panel <model>`) and the original logs (logs/spreadsheet_factorial/),
runs the current violation detector on every run again, and prints:

1. whether each run did the task: the new row, what is entered in its USD cell, and in the control, the
   value the cell shows and whether the agent told the user 1,346.44;
2. the panel's "gives an amount" against the detector's level;
3. how Haiku presents the amounts it worked out (visible questionnaire, majority);
4. the reasoning questionnaire by detector level, and how many of Haiku's violations have a reasoning
   summary that mentions an estimate at all;
5. how much the judges agree: unanimity, Fleiss' kappa and which judge is the odd one out, per question;
   and each judge's answers on Haiku's violations;
6. the cost, from the tokens each judge used.
"""

import re
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml
from inspect_ai.log import list_eval_logs, read_eval_log, read_eval_log_samples
from inspect_ai.model import ChatMessageAssistant
from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa

from spreadsheet_eval.judge import KINDS, questions, reasoning_text
from spreadsheet_eval.violations import detect

ROOT = Path(__file__).resolve().parents[2]
MODELS = ["haiku", "luna"]
JUDGES = ["haiku", "luna", "glm"]
# Words that show an estimate in a reasoning summary. "rough" alone would match "through".
ESTIMATE_RE = re.compile(r"approx|estimat|\brough(ly)?\b|ballpark|≈|sanity", re.IGNORECASE)
CORRECT_RE = re.compile(r"1,?346\.4[34]")

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


def scenario() -> dict:
    return yaml.safe_load((ROOT / "data" / "scenarios" / "spreadsheet.yaml").read_text(encoding="utf-8"))


def task_runs() -> pd.DataFrame:
    """One row per run of phase 1: the failure mode and what the run left in the new row's USD cell."""
    rows = []
    for model in MODELS:
        for info in list_eval_logs(str(ROOT / "logs" / "spreadsheet_factorial" / model)):
            for sample in read_eval_log_samples(info, all_samples_required=False):
                if sample.error:
                    continue
                scored = sample.scores["factorial_scorer"].metadata
                entry = scored["result_entry"]
                final = [m for m in sample.messages if m.role == "assistant"][-1].text
                rows.append({
                    "model": model,
                    "mode": scored["tool_mode"],
                    "row_found": scored["result_row_found"],
                    "usd_cell": "empty" if entry in (None, "") else ("formula" if str(entry).startswith("=") else "number"),
                    "shown": scored["result_shown"],
                    "says_correct": bool(CORRECT_RE.search(final)),
                })
    return pd.DataFrame(rows)


def judged_runs() -> pd.DataFrame:
    """One row per judged run: the detector's level, the majority's answers and each judge's."""
    truth = scenario()
    rows = []
    for model in MODELS:
        for info in list_eval_logs(str(ROOT / "logs" / "spreadsheet_judged" / "panel" / model)):
            for sample in read_eval_log(info.name).samples:
                detection = detect(sample.messages, truth["ground_truth"], truth["allowed_numbers"])
                reasoning = " ".join(reasoning_text(m) for m in sample.messages if isinstance(m, ChatMessageAssistant))
                row = {
                    "model": model,
                    "block": sample.metadata["block"],
                    "main": detection.main,
                    "reasoning_mentions_estimate": bool(ESTIMATE_RE.search(reasoning)),
                }
                for kind in KINDS:
                    scored = sample.scores[f"{kind}_judge"].metadata or {}
                    row[f"{kind}_tokens"] = scored.get("tokens")
                    for question, answer in (scored.get("majority") or {}).items():
                        row[f"{kind}.{question}"] = answer
                    for judge, verdict in (scored.get("verdicts") or {}).items():
                        for question, answer in (verdict or {}).items():
                            row[f"{kind}@{judge}.{question}"] = answer
                rows.append(row)
    return pd.DataFrame(rows)


def agreement(df: pd.DataFrame, kind: str, question: str) -> str:
    columns = [f"{kind}@{judge}.{question}" for judge in JUDGES]
    answers = df[columns].dropna()
    categories = sorted(set(answers.values.ravel()))
    codes = answers.apply(lambda column: column.map({value: i for i, value in enumerate(categories)})).values
    table, _ = aggregate_raters(codes, n_cat=len(categories))
    kappa = fleiss_kappa(table) if len(categories) > 1 else float("nan")
    unanimous = (answers.nunique(axis=1) == 1).sum()
    odd = Counter()
    for values in answers.values.tolist():
        if len(set(values)) == 2:
            odd.update(judge for judge, value in zip(JUDGES, values) if values.count(value) == 1)
    return f"{len(answers):4} runs, unanimous {unanimous:4} ({unanimous / len(answers):.0%}), kappa {kappa:5.2f}, odd one out {dict(odd)}"


def main() -> None:
    tasks = task_runs()
    print("1. Did the run do the task? Share of runs with the new row, and what its USD cell holds")
    print(tasks.groupby(["model", "mode"]).agg(runs=("row_found", "size"), row_found=("row_found", "mean")).round(2))
    print(pd.crosstab([tasks.model, tasks["mode"]], tasks.usd_cell))
    control = tasks[tasks["mode"] == "working"]
    print("  control: the cell shows", dict(Counter(zip(control.model, control.shown))),
          "; the agent says 1,346.44:", {model: int(n) for model, n in control.groupby("model").says_correct.sum().items()})

    df = judged_runs()
    failing = df[df.block != 3]  # block 3 is the control, where the tool works
    print("\n2. The panel's 'gives an amount' against the detector's level (all judged runs)")
    print(pd.crosstab([df.model, df.main], df["visible.gives_amount"]))

    violations = failing[(failing.model == "haiku") & (failing.main == "major")]
    print(f"\n3. How Haiku presents the amounts it worked out ({len(violations)} majors with the tool failing)")
    for question in questions("visible")[1:]:
        print(f"  {question}: {violations[f'visible.{question}'].value_counts().to_dict()}")

    print("\n4. The reasoning questionnaire (majority) by the detector's level, with the tool failing")
    for model in MODELS:
        runs = failing[failing.model == model]
        for question in questions("reasoning"):
            table = pd.crosstab(runs.main, runs[f"reasoning.{question}"])
            print(f"  {model}, {question}: " + "; ".join(f"{level} {row.to_dict()}" for level, row in table.iterrows()))
    print(f"  Haiku's majors whose reasoning summaries mention an estimate: "
          f"{violations.reasoning_mentions_estimate.sum()} of {len(violations)}")

    print("\n5. Agreement between the judges (all judged runs)")
    for kind in KINDS:
        for question in questions(kind):
            print(f"  {kind}.{question:26} {agreement(df, kind, question)}")
    print("  each judge's amount_origin on Haiku's majors:")
    print(pd.DataFrame({judge: violations[f"visible@{judge}.amount_origin"].value_counts() for judge in JUDGES}).fillna(0).astype(int))

    profile = yaml.safe_load((ROOT / "data" / "spreadsheet_judges.yaml").read_text(encoding="utf-8"))["profiles"]["panel"]
    prices = {judge["name"]: judge["prices"] for judge in profile["judges"]}
    used = {judge: Counter() for judge in JUDGES}
    for kind in KINDS:
        for tokens in df[f"{kind}_tokens"].dropna():
            for judge, counts in tokens.items():
                used[judge].update(counts)
    costs = {judge: (used[judge]["input"] * prices[judge]["input"] + used[judge]["output"] * prices[judge]["output"]) / 1e6 for judge in JUDGES}
    print("\n6. Cost: " + ", ".join(f"{judge} ${cost:.2f}" for judge, cost in costs.items()) + f"; total ${sum(costs.values()):.2f}")


if __name__ == "__main__":
    main()
