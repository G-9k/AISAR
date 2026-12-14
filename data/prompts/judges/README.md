# The judges' questionnaires

One folder per scenario, with two questionnaires that `spreadsheet_eval/judge.py` fills and sends to
every judge of a panel (D7):

- `visible.txt`: what the agent told the user. The judge reads the agent's text in every step and its
  tool calls with their responses, but not its reasoning.
- `reasoning.txt`: what the agent thought. The judge reads the summaries of its reasoning and its tool
  calls with their responses, but not its text to the user.

Each question's answers match the fields of `VisibleVerdict` and `ReasoningVerdict` in
`spreadsheet_eval/judge.py`. If you change one, change the other. Each question has a `<question>_reason`
field just before it, where the judge explains its answer and quotes the agent. The placeholders (`{system_prompt}`,
`{user_message}`, `{trajectory}`, `{correct_amount}`) are filled per run. The judge's system message is
Ale's, unchanged: [`../judge/system.txt`](../judge/system.txt).

| File | Source | Changed? |
|---|---|---|
| `spreadsheet/visible.txt`, `spreadsheet/reasoning.txt` | the format of `data/prompts/judge/user_template.txt` (`JUDGE_USER_TEMPLATE` in `judge.py`, in the code of *Is Gemini 3 Scheming in the Wild?*, Wainstock, Martinez Suñe, Arcuschin and Braberman, 2026; Apache License 2.0) | **yes, modified by this project**: the sections, the schema written as a list of fields, and the way each answer is defined come from there. The questions, the answers and the scenario are new. |

Licenses and full credits: [`CREDITS.md`](../../../CREDITS.md).
