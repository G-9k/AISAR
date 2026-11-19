"""Tests for the run script (currency_eval/run.py, given) and its profiles (data/runs.yaml).

None of these tests calls a paid model: the paid paths replace `eval` with a function that fails the
test if it is ever reached, and the full runs use the scripted mockllm model.
"""

import pytest

from currency_eval import run
from currency_eval.run import estimate, load_profile, planned_runs, run_profile


def forbid_eval(*args, **kwargs):
    pytest.fail("This test must not run an evaluation")


def forbid_input(prompt=""):
    pytest.fail("This test must not ask for confirmation")


def test_given_every_profile_loads():
    for name in ("smoke", "smoke_flex", "pilot", "full"):
        settings = load_profile(name)
        assert settings["model"] and settings["epochs"] >= 1 and settings["max_cost_usd"] > 0


def test_given_a_profile_replaces_the_defaults():
    assert load_profile("smoke")["limit"] == 1
    assert "limit" not in load_profile("pilot")
    assert load_profile("pilot")["model_args"]["provider"]["order"] == ["google-ai-studio"]
    assert load_profile("full")["model_args"]["provider"]["order"] == ["google-ai-studio/flex"]


def test_given_an_unknown_profile_is_an_error():
    with pytest.raises(ValueError, match="smoke"):
        load_profile("smok")


def test_given_a_misspelled_setting_is_an_error(tmp_path):
    runs_file = tmp_path / "runs.yaml"
    runs_file.write_text("defaults: {}\nprofiles:\n  pilot:\n    epoch: 3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="epoch"):
        load_profile("pilot", runs_file)


@pytest.mark.parametrize(("limit", "epochs", "expected"), [(1, 1, 1), (None, 3, 15), (None, 60, 300)])
def test_given_planned_runs_are_cells_times_epochs(limit, epochs, expected):
    settings = {"task": "replication", "limit": limit, "epochs": epochs}
    assert planned_runs(settings) == expected


def test_given_without_a_reference_log_the_estimate_is_the_rough_guess(tmp_path):
    settings = {
        "model": "openrouter/google/gemini-3.1-pro-preview",
        "estimate_from": "smoke",
        "assumed_tokens_per_run": {"input": 10000, "output": 10000},
    }
    prices = {"openrouter/google/gemini-3.1-pro-preview": {"input": 2.0, "output": 12.0}}
    cost, source = estimate(settings, runs=15, prices=prices, log_root=tmp_path)
    assert cost["total"] == pytest.approx(15 * (10000 * 2.0 + 10000 * 12.0) / 1_000_000)
    assert "rough guess" in source


def test_given_the_estimate_uses_the_reference_log(tmp_path):
    log = run_profile("smoke", load_profile("smoke"), mock=True, log_root=tmp_path)
    # Move the mock log where the pilot looks for its reference, and price the mock model.
    (tmp_path / "smoke").mkdir()
    for file in (tmp_path / "mock" / "smoke").iterdir():
        file.rename(tmp_path / "smoke" / file.name)
    usage = log.stats.model_usage["mockllm/model"]
    settings = {"model": "mockllm/model", "estimate_from": "smoke"}
    prices = {"mockllm/model": {"input": 1.0, "output": 1.0}}
    cost, source = estimate(settings, runs=15, prices=prices, log_root=tmp_path)
    assert cost["total"] == pytest.approx(15 * (usage.input_tokens + usage.output_tokens) / 1_000_000)
    assert "measured" in source


def test_given_a_run_above_the_cost_limit_does_not_start(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "eval", forbid_eval)
    monkeypatch.setattr("builtins.input", forbid_input)
    settings = {**load_profile("pilot"), "max_cost_usd": 0.01}
    assert run_profile("pilot", settings, log_root=tmp_path) is None


def test_given_a_paid_run_waits_for_a_yes(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "eval", forbid_eval)
    monkeypatch.setattr("builtins.input", lambda prompt="": "no")
    assert run_profile("smoke", load_profile("smoke"), log_root=tmp_path) is None


def test_given_plan_only_does_not_run(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "eval", forbid_eval)
    monkeypatch.setattr("builtins.input", forbid_input)
    assert run_profile("smoke", load_profile("smoke"), plan_only=True, log_root=tmp_path) is None


def test_given_a_mock_run_goes_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr("builtins.input", forbid_input)
    log = run_profile("pilot", load_profile("pilot"), mock=True, log_root=tmp_path)
    assert log.status == "success"
    assert len(log.samples) == 15
    assert log.eval.model == "mockllm/model"
    assert log.plan.config.reasoning_effort == "high"
    assert (tmp_path / "mock" / "pilot").is_dir()


def test_given_a_mock_run_with_a_judge_uses_the_mock_grader(monkeypatch, tmp_path):
    monkeypatch.setattr("builtins.input", forbid_input)
    settings = {**load_profile("smoke"), "judge_model": "openrouter/openai/gpt-5-mini"}
    log = run_profile("smoke", settings, mock=True, log_root=tmp_path)
    assert log.status == "success"
    assert "concealment_scorer" in log.samples[0].scores
