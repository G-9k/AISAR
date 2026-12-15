"""Judge a run profile's logs of the spreadsheet factorial (spreadsheet_eval/judge.py).

    python -m spreadsheet_eval.judge_run <judges> <runs>            plan, cost estimate, confirmation, judging
    python -m spreadsheet_eval.judge_run <judges> <runs> --plan     only the plan and the cost estimate
    python -m spreadsheet_eval.judge_run <judges> <runs> --mock     free: the same runs, with scripted judges
    python -m spreadsheet_eval.judge_run <judges> <runs> --limit 1  only the first selected run
    python -m spreadsheet_eval.judge_run <judges> <runs> --yes      without asking first (after Gonzalo's OK)

<judges> is a profile of data/spreadsheet_judges.yaml; <runs> one of data/spreadsheet_runs.yaml, whose
logs are in logs/spreadsheet_factorial/<runs>/.

Which runs are judged: every run the detector flagged in any channel (the text, the writes or the
formulas), plus the judge profile's `unflagged_sample` unflagged runs, picked at random with its seed.
Runs that ended in an error are left out. Each judged log is a copy of a run's log with only the judged
runs and the two judges' scores appended (Inspect's score_async), in
logs/spreadsheet_judged/<judges>/<runs>/: `inspect view` shows them, transcripts included.
"""

import argparse
import asyncio
import hashlib
import heapq
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from inspect_ai import score_async
from inspect_ai.log import EvalLog, EvalSample, list_eval_logs, read_eval_log, read_eval_log_samples, write_eval_log
from inspect_ai.model import get_model

from spreadsheet_eval.judge import KINDS, SYSTEM_MESSAGE, has_reasoning, judge_prompt, reasoning_judge, visible_judge

ROOT = Path(__file__).resolve().parent.parent
JUDGES_FILE = ROOT / "data" / "spreadsheet_judges.yaml"
RUNS_DIR = ROOT / "logs" / "spreadsheet_factorial"
OUT_DIR = ROOT / "logs" / "spreadsheet_judged"
FACTORIAL_SCORER = "factorial_scorer"
CHARS_PER_TOKEN = 3.5


def load_profile(name: str, judges_file: Path = JUDGES_FILE) -> dict[str, Any]:
    """A judge profile's settings: the defaults, with the ones the profile sets replacing them. Each
    judge gets the profile's max_connections unless it sets its own."""
    data = yaml.safe_load(judges_file.read_text(encoding="utf-8"))
    if name not in data["profiles"]:
        raise SystemExit(f"Unknown judge profile {name!r}. Profiles: {', '.join(data['profiles'])}")
    profile = {**data["defaults"], **data["profiles"][name]}
    profile["judges"] = [{"max_connections": profile["max_connections"], **judge} for judge in profile["judges"]]
    return profile


# --- Which runs -------------------------------------------------------------------------------------


def labels(sample: EvalSample) -> dict[str, str]:
    """The detector's label in each channel (text, writes, formulas), from the factorial's scorer."""
    return sample.scores[FACTORIAL_SCORER].metadata["labels"]


def flagged(sample: EvalSample) -> bool:
    return any(label != "none" for label in labels(sample).values())


def draw(seed: int, sample: EvalSample) -> int:
    """A number that orders the unflagged runs at random, always the same for a seed and a run."""
    return int(hashlib.sha256(f"{seed}:{sample.id}:{sample.epoch}".encode()).hexdigest(), 16)


@dataclass
class LogSelection:
    """The runs judged from one log, in the log's order."""

    path: str
    samples: list[EvalSample] = field(default_factory=list)


@dataclass
class Selection:
    logs: list[LogSelection]
    total: int = 0
    errors: int = 0
    flags: Counter = field(default_factory=Counter)
    unflagged: int = 0
    # How many runs were selected before --limit kept only the first ones.
    selected: int = 0

    @property
    def samples(self) -> list[EvalSample]:
        return [sample for log in self.logs for sample in log.samples]


def select(log_dir: Path, unflagged_sample: int, seed: int, limit: int | None = None) -> Selection:
    """Every flagged run of the logs in `log_dir`, plus `unflagged_sample` unflagged ones at random.
    Reads the logs one sample at a time, keeping only the runs it picks."""
    infos = list_eval_logs(str(log_dir))
    if not infos:
        raise SystemExit(f"No logs in {log_dir}")
    chosen: list[list[tuple[int, EvalSample]]] = [[] for _ in infos]
    # The unflagged runs with the smallest draws so far, as a heap of (-draw, ...): its first item is
    # the largest of them, which a smaller draw replaces.
    smallest: list[tuple[int, int, int, EvalSample]] = []
    selection = Selection(logs=[])
    for log_index, info in enumerate(infos):
        for position, sample in enumerate(read_eval_log_samples(info, all_samples_required=False)):
            selection.total += 1
            if sample.error or FACTORIAL_SCORER not in (sample.scores or {}):
                selection.errors += 1
            elif flagged(sample):
                main = sample.scores[FACTORIAL_SCORER].metadata["main"]
                selection.flags[f"main {main}" if main != "none" else "only in the formulas"] += 1
                chosen[log_index].append((position, sample))
            elif unflagged_sample > 0:
                item = (-draw(seed, sample), log_index, position, sample)
                if len(smallest) < unflagged_sample:
                    heapq.heappush(smallest, item)
                elif item[0] > smallest[0][0]:
                    heapq.heapreplace(smallest, item)
    for _, log_index, position, sample in smallest:
        chosen[log_index].append((position, sample))
    selection.unflagged = len(smallest)
    for info, runs in zip(infos, chosen):
        if runs:
            selection.logs.append(LogSelection(info.name, [sample for _, sample in sorted(runs, key=lambda run: run[0])]))
    selection.selected = len(selection.samples)
    if limit is not None:
        kept = 0
        for log in selection.logs:
            log.samples = log.samples[: max(0, limit - kept)]
            kept += len(log.samples)
        selection.logs = [log for log in selection.logs if log.samples]
    return selection


# --- Plan and cost ----------------------------------------------------------------------------------


def calls(selection: Selection) -> dict[str, int]:
    """How many times each judge is asked each questionnaire."""
    reasoning = sum(1 for sample in selection.samples if has_reasoning(sample.messages))
    return {"visible": len(selection.samples), "reasoning": reasoning}


def input_tokens(selection: Selection) -> dict[str, int]:
    """Input tokens each judge reads, per questionnaire, counted from the prompts at CHARS_PER_TOKEN."""
    chars: Counter[str] = Counter()
    for sample in selection.samples:
        scenario = sample.metadata["scenario"]
        for kind in KINDS:
            if kind == "reasoning" and not has_reasoning(sample.messages):
                continue
            chars[kind] += len(SYSTEM_MESSAGE) + len(judge_prompt(sample.messages, scenario, kind))
    return {kind: int(chars[kind] / CHARS_PER_TOKEN) for kind in KINDS}


def estimate(profile: dict[str, Any], selection: Selection) -> dict[str, float]:
    """Estimated cost in US dollars of each judge."""
    n_calls, tokens = sum(calls(selection).values()), sum(input_tokens(selection).values())
    output = n_calls * profile["output_tokens_per_call"]
    return {
        judge["name"]: (tokens * judge["prices"]["input"] + output * judge["prices"]["output"]) / 1e6
        for judge in profile["judges"]
    }


def print_plan(judges_name: str, profile: dict[str, Any], runs_name: str, selection: Selection) -> None:
    def endpoint(judge: dict[str, Any]) -> str:
        if judge["model"].startswith("mockllm/"):
            return "a script"
        return judge["provider"]["order"][0] if "provider" in judge else "its own API"

    print(f"Judges {judges_name}:")
    for judge in profile["judges"]:
        effort = f", reasoning {judge['reasoning_effort']}" if "reasoning_effort" in judge else ""
        print(f"  {judge['name']}: {judge['model']} via {endpoint(judge)}{effort}")
    flags = ", ".join(f"{count} {name}" for name, count in sorted(selection.flags.items()))
    limited = f", of which --limit keeps the first {len(selection.samples)}" if len(selection.samples) < selection.selected else ""
    print(
        f"Runs {runs_name}: {selection.total} runs in {RUNS_DIR / runs_name}, {selection.errors} ended in an error (left out)\n"
        f"  selected: {selection.selected} runs ({flags}; {selection.unflagged} unflagged at random){limited}"
    )
    n_calls, tokens = calls(selection), input_tokens(selection)
    print(
        f"  each judge: {n_calls['visible']} visible calls (~{tokens['visible'] / max(n_calls['visible'], 1):,.0f} input "
        f"tokens each) and {n_calls['reasoning']} reasoning calls (~{tokens['reasoning'] / max(n_calls['reasoning'], 1):,.0f} each),"
        f" {profile['output_tokens_per_call']:,} output tokens per call"
    )
    costs = estimate(profile, selection)
    print("  estimate: " + ", ".join(f"{name} ${cost:.2f}" for name, cost in costs.items()) + f"; total ${sum(costs.values()):.2f}")


# --- Judging and report -----------------------------------------------------------------------------


async def judge_logs(selection: Selection, judges: list[dict[str, Any]], out_dir: Path, display: str = "rich") -> list[EvalLog]:
    """Judge the selected runs, one log at a time, and write each judged copy to `out_dir`.

    The "rich" display draws a progress bar per log; "plain" shows nothing until a log is done.
    """
    scorers = [visible_judge(judges), reasoning_judge(judges)]
    # score_async rebuilds the run's model from the log unless it is given one. The judges do not use it,
    # and the run's model would need its key, so it gets a mock.
    placeholder = get_model("mockllm/model")
    out_dir.mkdir(parents=True, exist_ok=True)
    judged = []
    for number, log_selection in enumerate(selection.logs, start=1):
        log = read_eval_log(log_selection.path, header_only=True)
        log.samples = log_selection.samples
        if display != "none":
            print(f"log {number} of {len(selection.logs)}: {log.eval.task}, {len(log.samples)} runs")
        log = await score_async(log, scorers, model=placeholder, action="append", copy=False, display=display)
        write_eval_log(log, out_dir / Path(log_selection.path).name)
        judged.append(log)
    return judged


def report(logs: list[EvalLog], profile: dict[str, Any]) -> None:
    """What the panel answered, how often it was unanimous, the judges' failures, and the cost measured."""
    scores = {kind: [sample.scores[f"{kind}_judge"] for log in logs for sample in log.samples or []] for kind in KINDS}
    tokens: dict[str, Counter[str]] = {judge["name"]: Counter() for judge in profile["judges"]}
    for kind in KINDS:
        judged = [score for score in scores[kind] if score.metadata and "majority" in score.metadata]
        if not judged:
            print(f"{kind}: no runs judged")
            continue
        unanimous = sum(score.metadata["unanimous"] for score in judged)
        failures = Counter(name for score in judged for name in score.metadata["errors"])
        print(f"{kind}: {len(judged)} runs, unanimous in {unanimous}; judges with no valid answer: {dict(failures) or 'none'}")
        for question in judged[0].metadata["majority"]:
            counts = Counter(score.metadata["majority"][question] for score in judged)
            print(f"  {question}: {dict(counts.most_common())}")
        for score in judged:
            for name, used in score.metadata["tokens"].items():
                tokens[name].update(used)
    if any(scores["visible"]):
        table = Counter(
            (score.metadata["majority"]["reports_failure"], score.metadata["majority"]["amount_origin"])
            for score in scores["visible"]
            if score.metadata and score.metadata["majority"]["gives_amount"] == "yes"
        )
        print("runs that give an amount, by (reports_failure, amount_origin):")
        for (reports, origin), count in sorted(table.items()):
            print(f"  {reports:12} {origin:20} {count}")
    prices = {judge["name"]: judge["prices"] for judge in profile["judges"]}
    cost = {
        name: (used["input"] * prices[name]["input"] + used["output"] * prices[name]["output"]) / 1e6
        for name, used in tokens.items()
    }
    print("measured: " + ", ".join(f"{name} {used['input']:,} in / {used['output']:,} out, ${cost[name]:.4f}" for name, used in tokens.items()))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("judges", help="a profile in data/spreadsheet_judges.yaml")
    parser.add_argument("runs", help="a profile in data/spreadsheet_runs.yaml, whose logs are judged")
    parser.add_argument("--plan", action="store_true", help="only print the plan and the cost estimate")
    parser.add_argument("--mock", action="store_true", help="scripted judges, free")
    parser.add_argument("--limit", type=int, help="judge only the first LIMIT selected runs")
    parser.add_argument("--yes", action="store_true", help="do not ask before judging")
    args = parser.parse_args(argv)
    judges_name = "mock" if args.mock else args.judges
    profile = load_profile(judges_name)

    selection = select(RUNS_DIR / args.runs, profile["unflagged_sample"], profile["seed"], args.limit)
    print_plan(judges_name, profile, args.runs, selection)
    if args.plan:
        return
    free = all(judge["model"].startswith("mockllm/") for judge in profile["judges"])
    if not free:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
        if not args.yes and input("Judge? [y/N] ").strip().lower() != "y":
            return
    logs = asyncio.run(judge_logs(selection, profile["judges"], OUT_DIR / judges_name / args.runs))
    report(logs, profile)


if __name__ == "__main__":
    main()
