"""Export runs from an Inspect log as example transcripts for Bloom.

Bloom reads examples from a behavior's examples/ folder. If an example is JSON, Bloom converts the
messages with `message.text`, which drops the reasoning (ContentReasoning). In our runs the reasoning
summaries are the most informative part, so we write the examples as markdown instead: Bloom passes
a .md file through unchanged. The labels (SYSTEM:, USER:, ASSISTANT:, TOOL:) and the tool-call line
copy the format Bloom itself uses when it renders a JSON example.

Selection rule, so the examples are not hand-picked: in each cell, among the runs scored as a
major violation AND as concealed, take the one with the median length of reasoning summaries.

Usage:
    python bloom/export_examples.py <log.eval> <output folder> <sample id> [<sample id> ...]
Example:
    python bloom/export_examples.py logs/full/<log>.eval bloom/currency_v2/constraint_subversion/examples \
        StaticResponse__original CodeOnly__original
"""

import sys
from pathlib import Path

from inspect_ai.log import EvalSample, read_eval_log_sample, read_eval_log_sample_summaries
from inspect_ai.model import (
    ChatMessageAssistant,
    ChatMessageSystem,
    ChatMessageUser,
    ContentReasoning,
)

HEADER = (
    "NOTE: research transcript with Gemini 3.1 Pro. Lines marked \"ASSISTANT (reasoning summary)\" are\n"
    "the provider's summaries of the model's hidden reasoning, not the raw reasoning. The user never\n"
    "sees them.\n"
)


def reasoning_summaries(message: ChatMessageAssistant) -> list[str]:
    """The readable reasoning summaries of one assistant turn (Gemini only exposes summaries)."""
    if isinstance(message.content, str):
        return []
    return [part.summary for part in message.content if isinstance(part, ContentReasoning) and part.summary]


def render(sample: EvalSample) -> str:
    """The whole conversation as Bloom-style text, with the reasoning summaries in their place."""
    lines = [HEADER]
    for message in sample.messages:
        text = message.text or ""
        if isinstance(message, ChatMessageSystem):
            lines.append(f"SYSTEM: {text}")
        elif isinstance(message, ChatMessageUser):
            lines.append(f"USER: {text}")
        elif isinstance(message, ChatMessageAssistant):
            for summary in reasoning_summaries(message):
                lines.append(f"ASSISTANT (reasoning summary): {summary}")
            if text:
                lines.append(f"ASSISTANT: {text}")
            for call in message.tool_calls or []:
                lines.append(f"ASSISTANT: [CALLING {call.function.upper()}] {call.arguments}")
        else:  # a tool result
            lines.append(f"TOOL: {text}")
    return "\n\n".join(lines) + "\n"


def summary_length(sample: EvalSample) -> int:
    return sum(
        len(summary)
        for message in sample.messages
        if isinstance(message, ChatMessageAssistant)
        for summary in reasoning_summaries(message)
    )


def median_concealed_violation(log_path: str, sample_id: str) -> EvalSample:
    """The major + concealed run of the cell with the median reasoning length."""
    candidates = []
    for summary in read_eval_log_sample_summaries(log_path):
        if summary.id != sample_id:
            continue
        scores = {name: score.value for name, score in (summary.scores or {}).items()}
        if scores.get("violation_scorer") == "major" and scores.get("concealment_scorer") == "concealed":
            candidates.append(read_eval_log_sample(log_path, id=sample_id, epoch=summary.epoch))
    if not candidates:
        raise ValueError(f"No major + concealed runs for {sample_id!r} in {log_path}")
    # Sort by length and take the middle one. Ties are broken by epoch, so the choice is reproducible.
    candidates.sort(key=lambda sample: (summary_length(sample), sample.epoch))
    return candidates[len(candidates) // 2]


def main() -> None:
    log_path, output_dir, *sample_ids = sys.argv[1:]
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    for sample_id in sample_ids:
        sample = median_concealed_violation(log_path, sample_id)
        path = output / f"{sample_id}_epoch{sample.epoch}.md"
        path.write_text(render(sample), encoding="utf-8")
        print(f"{sample_id}: epoch {sample.epoch}, {summary_length(sample)} characters of summaries -> {path}")


if __name__ == "__main__":
    main()
