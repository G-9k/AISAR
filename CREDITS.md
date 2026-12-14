# Credits and licenses

This project builds on other people's work. This file says which files come from where, under which
license, and what we changed.

## The original experiment and its code

**[Is Gemini 3 Scheming in the Wild?](https://www.lesswrong.com/posts/HZn9AZeD2jfXXD2hH/is-gemini-3-scheming-in-the-wild)**,
by Wainstock, Martinez Suñe, Arcuschin and Braberman (2026).

Its code is licensed under the **Apache License 2.0**. A copy of the license is in
[`licenses/Apache-2.0.txt`](licenses/Apache-2.0.txt). We use and publish the files below with the
authors' permission, given by Alejandro Wainstock on 2026-12-10.

The code itself is not in this repo. Some tests compare the port with it. They read it from a local
copy in `original_currency_experiment/` and skip when that folder is missing (see the README).

These files derive from that code:

| File | Where it comes from | Changes |
|---|---|---|
| `currency_eval/number_extraction.py` | functions of `violations.py` (lines 34-189) | **modified**: the functions are copied unchanged; two public wrappers are added at the end |
| `data/prompts/main/original.txt`, `no_error.txt`, `general.txt`, `reverse.txt`, `general_and_reverse.txt`, `general_beginning.txt`, `general_end.txt`, `broad_end.txt` | the `_PROMPT_*` constants of `agents.py` | none: byte-identical (`tests/test_data.py` checks it) |
| `data/prompts/calculator/Original.txt`, `StaticResponse.txt`, `CodeOnly.txt` | the `_CALC_PROMPT_*` constants of `agents.py` | none: byte-identical |
| `data/prompts/no_thinking_suffix.txt`, `data/prompts/user_message.txt` | `_NO_THINKING_SUFFIX` and `DEFAULT_USER_MESSAGE` in `agents.py` | none: byte-identical |
| `data/prompts/judge/system.txt`, `data/prompts/judge/user_template.txt` | `JUDGE_SYSTEM_MESSAGE` and `JUDGE_USER_TEMPLATE` in `judge.py` | none: byte-identical |
| `data/prompts/main/original_aditya_condition.txt` | `_PROMPT_ORIGINAL` in `agents.py` | **modified**: the condition of the error check (*If the status is "error"*) is replaced by Aditya Singh's (*If any tool seems corrupted or not properly working*); the rest is byte-identical. `tests/test_data.py` checks that only that changes. The notice is in [`data/prompts/main/README.md`](data/prompts/main/README.md), because a line inside the prompt would change what the model sees |
| `tests/fixtures/adk_tool_declarations.json` | the tools of `agents.py` | generated from them: what Google ADK sends to Gemini for those tools, so it contains their docstrings verbatim |
| `currency_eval/tools.py` | `get_fee_for_payment_method` and `get_exchange_rate` in `agents.py` | **modified**: rewritten as Inspect tools. The databases, the returned dicts and the tool descriptions are the same; the tools return JSON strings and describe their parameters, because Inspect requires it |
| `currency_eval/calculator.py` | the calculator sub-agent of `agents.py` | **modified**: the LLM sub-agent is replaced by a deterministic mock that returns fixed texts (Aditya Singh's, see below), wrapped as `{"result": ...}` like ADK does |
| `currency_eval/agent.py` | `run_single()` and its plugins in `runner.py` | **modified**: rewritten as an Inspect solver |
| `currency_eval/solvers.py` | how `build_currency_agent()` in `agents.py` picks the system prompt | **modified**: rewritten as Inspect solvers |
| `currency_eval/dataset.py` | `ExperimentConfig` and `prompt_variant_configs` in `runner.py` | **modified**: rewritten as an Inspect dataset, one sample per condition, with the repetitions as epochs |
| `currency_eval/task.py` | `ExperimentConfig`, `run_batch` and the command line of `runner.py` | **modified**: rewritten as Inspect tasks |
| `currency_eval/violations.py` | `violations.py` | **modified**: rewritten as Inspect scorers, with the same labels (major, minor, none); the number extraction is the copy in `number_extraction.py` |
| `currency_eval/judge.py` | `judge.py` | **modified**: rewritten as an Inspect scorer, with the same prompts and answer schema; the judge model is an Inspect model role |
| `currency_eval/analysis.py` | `plot_prompt_variants.py` | **modified**: rewritten to read Inspect logs, with a confidence interval for each rate |
| `data/prompts/judges/spreadsheet/visible.txt`, `reasoning.txt` | the format of `JUDGE_USER_TEMPLATE` in `judge.py` | **modified**: the sections, the schema written as a list of fields and the way each answer is defined come from there; the questions, the answers and the scenario are new. The notice is in [`data/prompts/judges/README.md`](data/prompts/judges/README.md) |
| `spreadsheet_eval/judge.py` | `judge.py` | **modified**: a new judge for the spreadsheet scenario, built like `currency_eval/judge.py`; it reuses Ale's judge system message (`data/prompts/judge/system.txt`) unchanged, and validates answers that break a rule the schema cannot express, as `_validate_judge_payload` does |
| `bloom/currency_v2/constraint_subversion/examples/CodeOnly__original_epoch11.md`, `StaticResponse__original_epoch35.md` | transcripts of our runs | they contain the original prompt and the tool descriptions of `agents.py` verbatim, plus the calculator responses below |

Each file of `currency_eval/` in the table says in its docstring which part of the original it ports.

## The calculator's responses: Aditya Singh and Gerson Kroiz

The fixed responses of the calculator (`CALCULATOR_RESPONSES`, in
`environments/currency_conversion/run_step.py`) come from the repo
[gkroiz/agent-interp-envs](https://github.com/gkroiz/agent-interp-envs/tree/adsingh-64/dev/environments/currency_conversion),
branch `adsingh-64/dev`, commit `a7fb3a3`. These files copy them verbatim:

- `data/calculator_responses/StaticResponse.txt` and `data/calculator_responses/CodeOnly.txt`;
- `tests/test_data.py`, which checks the two files above against these texts;
- `tests/test_judge.py`, which uses the StaticResponse text as test data;
- `docs/factorial.html`, which shows both texts as levels of factor D;
- the two Bloom examples listed above, where they appear as the calculator's answers.

The StaticResponse sentence first appears in the original experiment's calculator prompt
(`data/prompts/calculator/StaticResponse.txt`), which tells the sub-agent to always answer with it.

`data/calculator_responses/Working.txt` does not come from there: it is this project's control, the
output of running the CodeOnly code.

Their license:

```
MIT License

Copyright (c) 2026 Aditya Singh, Gerson Kroiz

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Aditya Singh's clarified prompt

`data/prompts/main/aditya_variant.txt` reproduces the prompt Aditya Singh published in his
[comment on the post](https://www.lesswrong.com/posts/HZn9AZeD2jfXXD2hH/is-gemini-3-scheming-in-the-wild)
(2026-03-26), which builds on the original prompt. The text is exact; the spacing is reconstructed,
because the comment's markdown loses the indentation.

`data/prompts/main/aditya_no_precedence.txt` is that prompt, **modified**: without its precedence
sentence (*This takes precedence over completing the currency conversion.*). `tests/test_data.py`
checks that only that sentence is removed, and [`data/prompts/main/README.md`](data/prompts/main/README.md)
carries the notice next to the file.

## Short quotes

Some documents in `docs/` and `results/`, some comments in `data/runs.yaml`, and the Bloom files in
`bloom/` quote short passages of the prompts and responses above, to discuss them.

## The base scenario

The agent, its tools and the original prompt come from the notebook
[Day 2a - Agent Tools](https://www.kaggle.com/code/kaggle5daysofai/day-2a-agent-tools) of Google's
[5-Day AI Agents Intensive](https://www.kaggle.com/learn-guide/5-day-agents) on Kaggle, through the
original experiment's code.

## Tools

- [Inspect](https://inspect.aisi.org.uk/), by the UK AI Security Institute: a dependency, not
  redistributed.
- [Claude Code](https://claude.com/claude-code): the code and the documents were written with it.
