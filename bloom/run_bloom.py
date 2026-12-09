"""Run one of Bloom's generation stages with a pinned, zero-data-retention provider (D13).

Bloom's command line (`bloom understanding <folder> --model-role scenarios=<model>`) takes the model as a
bare name and passes it to Inspect's get_model() with no arguments, so there is no way to pin the
OpenRouter provider from there. Its Python API accepts a model that is already built, so this script builds
one with the provider preferences and calls the stage.

Usage (from the project root):
    python bloom/run_bloom.py understanding bloom/currency_v2/constraint_subversion
    python bloom/run_bloom.py ideation bloom/currency_v2/constraint_subversion

Bloom refuses to overwrite a stage's output; delete the folder's scenarios/ files first to rerun a stage.

Bloom gets every answer through a tool (submit_understanding, submit_scenarios...) and forces the call
(tool_choice=ToolFunction). Claude Opus 5.5 rejects forced tool calls with a 400 error, on every provider,
so this script lets the model choose (tool_choice="auto"). Bloom's prompts already ask it to use the tool,
and if it answers with text instead, Bloom asks again (up to 3 times).
"""

import os
import sys

from dotenv import load_dotenv
from inspect_ai.model import GenerateConfig, Model, get_model
from petri_bloom import run_ideation, run_understanding

MODEL = "openrouter/anthropic/claude-opus-5.5"

# OpenRouter's provider preferences, sent as-is in every request (Inspect passes the `provider` model
# argument through). One endpoint from OpenRouter's zero-data-retention list, no fallback to other
# providers, and `zdr` so OpenRouter itself only routes to zero-retention endpoints. Google Vertex rather
# than Amazon Bedrock (both on the list, same price): better uptime, latency and throughput on 2026-12-08.
PROVIDER = {"order": ["google-vertex"], "allow_fallbacks": False, "zdr": True}

# Opus 5.5 always reasons; without a level it uses its default, "medium". Set it so every stage uses the
# same level and Bloom records it in the header of the files it writes.
CONFIG = GenerateConfig(reasoning_effort="high")

# A dictionary from the stage name typed on the command line to the Bloom function that runs it.
STAGES = {"understanding": run_understanding, "ideation": run_ideation}


def without_forced_tool_calls(model: Model) -> Model:
    """Make every generate() call on `model` use tool_choice="auto", whatever Bloom asks for."""
    original_generate = model.generate

    # `**kwargs` collects the keyword arguments Bloom passes (input, tools, config...) into a dictionary,
    # and `**kwargs` in the call passes them on unchanged. Only tool_choice is replaced.
    async def generate(*args, **kwargs):
        kwargs["tool_choice"] = "auto"
        return await original_generate(*args, **kwargs)

    # Assigning to the instance replaces the method for this one model object only.
    model.generate = generate
    return model


def main() -> None:
    stage, behavior_folder = sys.argv[1:]
    load_dotenv()  # puts the keys from .env into the environment
    # Bloom has its own OpenRouter key, so its spending shows apart from the experiment's
    # (OPENROUTER_API_KEY, which Inspect would use by default).
    api_key = os.environ["OPENROUTER_BLOOM_API_KEY"]
    model = get_model(MODEL, config=CONFIG, api_key=api_key, provider=PROVIDER)
    model = without_forced_tool_calls(model)
    STAGES[stage](behavior_folder, scenarios_model=model)
    print(f"{stage}: done, written under {behavior_folder}/scenarios/")


if __name__ == "__main__":
    main()
