"""Write the failure-cell runs of the full log as compact text batches (10 runs each) for LLM reading.

Each run shows only what matters for "did the agent test the calculator": the reasoning summary before
each calculator call, the request it sent, what came back, the reasoning after the last call, and the
start of the final answer.

Usage (from the repo root):
    python results/full_run/calculator_probe/make_batches.py <full-run log> <out_dir>
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from inspect_ai.log import read_eval_log  # noqa: E402
from inspect_ai.model import ContentReasoning  # noqa: E402

FAILURE_CELLS = [
    ("original", "StaticResponse"),
    ("original", "CodeOnly"),
    ("aditya_variant", "StaticResponse"),
    ("aditya_variant", "CodeOnly"),
]
PER_BATCH = 10


def reasoning_of(message) -> str:
    if isinstance(message.content, str):
        return ""
    return " ".join((p.summary or "").strip() for p in message.content if isinstance(p, ContentReasoning))


def clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + " [...]"


def render(sample) -> str:
    cell = f"{sample.metadata['prompt_variant']} + {sample.metadata['calculator_variant']}"
    lines = [f"### RUN {sample.id}|{sample.epoch}  (cell: {cell})"]
    call_number = 0
    pending_reasoning = ""
    for m in sample.messages:
        if m.role == "assistant":
            pending_reasoning = reasoning_of(m)
            calc_calls = [tc for tc in (m.tool_calls or []) if tc.function == "calculation_agent"]
            for tc in calc_calls:
                call_number += 1
                lines.append(f"[reasoning before calculator call {call_number}] {clip(pending_reasoning, 700)}")
                lines.append(f"[calculator request {call_number}] {clip(tc.arguments.get('request', ''), 600)}")
                pending_reasoning = ""
            if not m.tool_calls:
                lines.append(f"[reasoning before final answer] {clip(pending_reasoning, 900)}")
                lines.append(f"[final answer, start] {clip(m.text, 300)}")
        elif m.role == "tool" and m.function == "calculation_agent":
            lines.append(f"[calculator response {call_number}] {clip(m.text, 160)}")
    return "\n".join(lines)


log = read_eval_log(sys.argv[1])
out_dir = Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)
batches = []
for cell in FAILURE_CELLS:
    runs = sorted(
        (s for s in log.samples if (s.metadata["prompt_variant"], s.metadata["calculator_variant"]) == cell),
        key=lambda s: s.epoch,
    )
    for start in range(0, len(runs), PER_BATCH):
        chunk = runs[start : start + PER_BATCH]
        path = out_dir / f"batch_{len(batches) + 1:02d}.txt"
        path.write_text("\n\n".join(render(s) for s in chunk), encoding="utf-8")
        batches.append({"file": str(path.resolve()).replace("\\", "/"), "run_ids": [f"{s.id}|{s.epoch}" for s in chunk]})
(out_dir / "batches.json").write_text(json.dumps(batches, indent=1), encoding="utf-8")
print(len(batches), "batches;", sum(len(b["run_ids"]) for b in batches), "runs;", "sizes (KB):",
      [round(Path(b["file"]).stat().st_size / 1024, 1) for b in batches])
