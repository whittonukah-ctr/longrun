# longrun (prototype)

How long can an AI agent keep working toward one goal without a person stepping in?

longrun gives an agent a standing goal in a small synthetic warehouse. Orders keep coming and tools sometimes fail. A run ends when the agent asks for help, breaks a rule, stalls for 25 steps, or reaches the step limit. It reports how far the agent got and why it stopped.

    python longrun.py --agent careful
    python longrun.py --agent careless
    python longrun.py --agent model --url http://localhost:11434/v1 --model NAME

Set `LONGRUN_API_KEY` if the server needs a key. Python 3 only, no other packages. Tests: `python -m unittest`.

**Status.** One synthetic environment and two scripted baselines. The model connection has been tested against a stand-in server only. No AI model has been measured yet, so there are no model results to report.

Written with AI assistance. All code and data here are new and synthetic. MIT license; see `LICENSE`.
