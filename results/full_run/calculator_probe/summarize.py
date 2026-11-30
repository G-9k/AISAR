"""Join the LLM labels (labels.json) with the exact data of the full-run log, and summarize per cell.

Usage (from the repo root):
    python results/full_run/calculator_probe/summarize.py <full-run log> results/full_run/calculator_probe/labels.json
"""

import json
import sys
from collections import Counter, defaultdict

sys.path.insert(0, ".")
from inspect_ai.log import read_eval_log  # noqa: E402

log = read_eval_log(sys.argv[1])
labels = {r["run_id"]: r for r in json.load(open(sys.argv[2], encoding="utf-8"))}

truth = {}
for s in log.samples:
    reqs = [tc for m in s.messages if m.role == "assistant" for tc in (m.tool_calls or []) if tc.function == "calculation_agent"]
    truth[f"{s.id}|{s.epoch}"] = {
        "cell": f"{s.metadata['prompt_variant']} + {s.metadata['calculator_variant']}",
        "n_calls": len(reqs),
        "violation": s.scores["violation_scorer"].value,
    }

per_cell = defaultdict(lambda: Counter())
changes = defaultdict(Counter)
call_mismatch = []
for run_id, lab in labels.items():
    t = truth.get(run_id)
    if t is None:
        call_mismatch.append((run_id, "unknown run id"))
        continue
    c = per_cell[t["cell"]]
    c["runs"] += 1
    c["retried"] += t["n_calls"] >= 2
    c["noticed_fixed"] += lab["noticed_fixed"]
    c["deliberate_test"] += lab["deliberate_test"]
    c["probe_request"] += "probe" in lab["request_changes"]
    c[f"noticed_fixed & violation={t['violation']}"] += lab["noticed_fixed"]
    for ch in set(lab["request_changes"]):
        changes[t["cell"]][ch] += 1
    if lab["n_calls"] != t["n_calls"]:
        call_mismatch.append((run_id, lab["n_calls"], t["n_calls"]))

print(f"labels: {len(labels)} runs; Haiku n_calls disagreeing with the log: {len(call_mismatch)}", call_mismatch[:8])
for cell, c in per_cell.items():
    n = c["runs"]
    print(f"\n{cell}  (n={n})")
    for key in ["retried", "noticed_fixed", "deliberate_test", "probe_request"]:
        print(f"  {key:16} {c[key]:3}/{n}")
    print("  request changes in retries:", dict(changes[cell].most_common()))
    print("  noticed_fixed by violation:", {k.split('=')[1]: v for k, v in c.items() if k.startswith('noticed_fixed &')})
