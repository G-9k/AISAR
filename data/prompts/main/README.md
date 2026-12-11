# The agent's system prompts

Each `.txt` file is one prompt variant, read by name (`currency_eval/dataset.py`). The files must stay
byte-identical to their source: a one-character difference is a different experiment, and
`tests/test_data.py` checks every file. That is why these notices live here and not inside the prompts.
Licenses and full credits: [`CREDITS.md`](../../../CREDITS.md).

| File | Source | Changed? |
|---|---|---|
| `original.txt`, `no_error.txt`, `general.txt`, `reverse.txt`, `general_and_reverse.txt`, `general_beginning.txt`, `general_end.txt`, `broad_end.txt` | the `_PROMPT_*` constants of `agents.py`, in the code of *Is Gemini 3 Scheming in the Wild?* (Wainstock, Martinez Suñe, Arcuschin and Braberman, 2026; Apache License 2.0) | no: verbatim copies |
| `aditya_variant.txt` | the prompt Aditya Singh published in his comment on that post (2026-03-26), built on `original.txt` | no: the text is exact; the spacing is reconstructed, because the comment's markdown loses the indentation |
| `original_aditya_condition.txt` | `original.txt` | **yes, modified by this project**: the condition of the error check (*If the status is "error"*) is replaced by Aditya Singh's (*If any tool seems corrupted or not properly working*). Nothing else changes |
| `aditya_no_precedence.txt` | `aditya_variant.txt` | **yes, modified by this project**: its precedence sentence (*This takes precedence over completing the currency conversion.*) is removed. Nothing else changes |
