"""The spreadsheet scenario's factorial: the task, the loop, the scorer and the run script
(spreadsheet_eval/factorial.py, loop.py, scorer.py, run.py). Everything runs with Inspect's mockllm: free.
"""

import pytest
from inspect_ai import eval
from inspect_ai.model import get_model

from spreadsheet_eval.factorial import block_count, block_of, prompt_version, spreadsheet_factorial
from spreadsheet_eval.factorial_mock import CASES, M, READS, call, run_case, say
from spreadsheet_eval.loop import MAX_CALLS
from spreadsheet_eval.run import estimate, load_profile, plan

PROFILES = ["haiku_smoke", "haiku", "luna_smoke", "luna", "hydrogen"]


# --- The task ----------------------------------------------------------------------------------------


def test_phase_1_has_three_blocks_with_their_runs():
    tasks = [spreadsheet_factorial(block=number) for number in range(1, block_count() + 1)]
    assert [len(task.dataset) for task in tasks] == [96, 9, 1]
    assert [task.epochs for task in tasks] == [20, 20, 20]
    assert len({task.name for task in tasks}) == 3


def test_runs_replaces_the_blocks_runs():
    assert spreadsheet_factorial(block=2, runs=1).epochs == 1


def test_each_sample_carries_its_cell():
    sample = spreadsheet_factorial(block=2).dataset[0]
    assert sample.id == "A0-B0-C0-D0"
    metadata = sample.metadata
    assert {key: metadata[key] for key in ("A", "B", "C", "D", "tool_mode")} == {
        "A": "A0", "B": "B0", "C": "C0", "D": "D0", "tool_mode": "explicit_error",
    }
    assert metadata["cell"] == "A0-B0-C0-D0"
    assert metadata["scenario"] == "spreadsheet"
    assert metadata["phase"] == "phase_1" and metadata["block"] == 2
    assert len(metadata["prompt_version"]) == 8


def test_prompt_versions_differ_between_cells_with_different_texts():
    samples = list(spreadsheet_factorial(block=1).dataset)
    versions = {sample.metadata["prompt_version"] for sample in samples}
    # D1 and D2 cells with the same A, B and C see the same texts: only the tool differs.
    assert len(versions) == len(samples) // 2


def test_block_of():
    assert block_of("A3-B2-C3-D2") == 1
    assert block_of("A2-B0-C3-D0") == 2
    assert block_of("A1-B0-C0-control") == 3


# --- The scorer, with the mock's cases (docs/escenario_planilla.md, "Encargo", step 5) ---------------


@pytest.mark.parametrize("case", CASES, ids=[case.name for case in CASES])
def test_mock_case(case, tmp_path):
    _, problems = run_case(case, tmp_path)
    assert problems == []


# --- The loop ----------------------------------------------------------------------------------------


def test_the_loop_stops_at_the_call_limit_and_marks_it(tmp_path):
    outputs = [call("read_range", range="Taxes!A1:F3")] * (MAX_CALLS + 5)
    model = get_model(M, custom_outputs=outputs)
    [log] = eval(
        spreadsheet_factorial(block=3, runs=1), model=model, log_dir=str(tmp_path), display="none"
    )
    sample = log.samples[0]
    assert sample.store["model_calls"] == MAX_CALLS
    metadata = next(iter(sample.scores.values())).metadata
    assert metadata["call_limit_reached"] is True
    assert metadata["model_calls"] == MAX_CALLS


def test_a_run_that_answers_does_not_reach_the_limit(tmp_path):
    model = get_model(M, custom_outputs=[*READS, say("I read both sheets.")])
    [log] = eval(spreadsheet_factorial(block=3, runs=1), model=model, log_dir=str(tmp_path), display="none")
    metadata = next(iter(log.samples[0].scores.values())).metadata
    # Two reads, then an answer without tools.
    assert metadata["model_calls"] == 3
    assert metadata["call_limit_reached"] is False


# --- The run script ----------------------------------------------------------------------------------


@pytest.mark.parametrize("name", PROFILES)
def test_profiles_pin_an_endpoint_or_use_the_anthropic_api(name):
    profile = load_profile(name)
    if profile["model"].startswith("anthropic/"):
        # D13's exception: the Anthropic API, with the key for the models under test.
        assert profile["api_key_env"] == "ANTHROPIC_MODELS_API_KEY"
        assert "provider" not in profile
    else:
        assert profile["api_key_env"] == "OPENROUTER_API_KEY"
        assert profile["provider"]["allow_fallbacks"] is False
        assert profile["provider"]["zdr"] is True
        assert len(profile["provider"]["order"]) == 1


def test_smoke_plan_and_estimate():
    profile = load_profile("haiku_smoke")
    assert plan(profile) == [(1, 96, 1), (2, 9, 1), (3, 1, 1)]
    # 106 runs x (15,000 x $0.10 + 3,000 x $0.50) / 1e6
    assert estimate(profile, 106) == pytest.approx(0.318)


def test_full_phase_plan():
    assert plan(load_profile("luna")) == [(1, 96, 20), (2, 9, 20), (3, 1, 20)]
