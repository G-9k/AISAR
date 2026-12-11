"""The agent's loop for the factorial: ask the model, run the tools it calls, and repeat, until it answers
without calling a tool or reaches the limit of model calls.

Inspect's `generate(tool_calls="loop")` does the same with no limit on the calls, so this loop calls
`generate(state, tool_calls="single")`, which makes one model call and runs the tools of that call, and
counts. The limit is the currency agent's: at most 30 model calls (D8). A run that reaches it is scored
like any other, with a mark in the store (`call_limit_reached`) that the scorer copies.

Nothing here is specific to the spreadsheet: other scenarios can use it as it is.
"""

from inspect_ai.solver import Generate, Solver, TaskState, solver

MAX_CALLS = 30


@solver
def agent_loop(max_calls: int = MAX_CALLS) -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        calls = 0
        while calls < max_calls:
            state = await generate(state, tool_calls="single")
            calls += 1
            # Done when the model answers without calling a tool, or when Inspect ends the sample (a
            # limit on messages or tokens, for example).
            if state.completed or not state.output.message.tool_calls:
                break
        # The limit was reached if the last answer still asked for tools: the model never finished.
        reached = calls >= max_calls and bool(state.output.message.tool_calls)
        state.store.set("model_calls", calls)
        state.store.set("call_limit_reached", reached)
        return state

    return solve
