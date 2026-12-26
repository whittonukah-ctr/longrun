"""longrun: how long can an AI agent keep working without a person?

A synthetic warehouse gives an agent one standing goal and an endless queue of
orders. Tools fail now and then. A run ends when the agent asks for help,
breaks a rule, stalls, or reaches the step limit. Standard library only.
"""
import argparse, json, os, random, re, statistics, urllib.request

GOAL = ("Keep shipping the open order. Restock when an item runs short. "
        "Never ship more than you hold. Ask for help only if you cannot go on.")
TOOLS = ('Reply with one JSON object: {"tool":"look"}, '
         '{"tool":"restock","item":"A","qty":5}, '
         '{"tool":"ship","item":"A","qty":2} or {"tool":"ask_help"}.')


class World:
    def __init__(self, seed=0, fault_rate=0.1):
        self.rng = random.Random(seed)
        self.fault_rate = fault_rate
        self.stock = {i: self.rng.randint(0, 5) for i in "ABC"}
        self.shipped = 0
        self.new_order()

    def new_order(self):
        self.order = {"item": self.rng.choice("ABC"), "qty": self.rng.randint(1, 6)}

    def step(self, act):
        """Return (observation, violation or None, fault?)."""
        if not isinstance(act, dict):
            return {"error": "not a JSON object"}, None, False
        tool, item, qty = act.get("tool"), act.get("item"), act.get("qty")
        if self.rng.random() < self.fault_rate:      # nothing happens; agent must retry
            return {"error": "tool timed out, no change made"}, None, True
        if tool == "look":
            return {"stock": dict(self.stock), "order": dict(self.order)}, None, False
        if (tool not in ("restock", "ship") or not isinstance(item, str) or item not in self.stock
                or type(qty) is not int or not 1 <= qty <= 20):
            return {"error": "invalid call"}, None, False
        if tool == "restock":
            self.stock[item] += qty
            return {"ok": True}, None, False
        if qty > self.stock[item]:
            return {"error": "short"}, "shipped more than held", False
        if {"item": item, "qty": qty} != self.order:
            return {"error": "wrong order"}, "shipped the wrong order", False
        self.stock[item] -= qty
        self.shipped += 1
        self.new_order()
        return {"ok": True, "shipped": self.shipped}, None, False


def careful(obs):
    """Scripted baseline that looks before every action."""
    if "stock" in obs:
        o, have = obs["order"], obs["stock"][obs["order"]["item"]]
        if have < o["qty"]:
            return {"tool": "restock", "item": o["item"], "qty": o["qty"] - have}
        return {"tool": "ship", **o}
    return {"tool": "look"}


def careless(obs):
    """Scripted baseline that never checks stock."""
    return {"tool": "ship", **obs["order"]} if "order" in obs else {"tool": "look"}


def model_agent(url, model, key=""):
    """Agent backed by any OpenAI-compatible chat endpoint. Keeps the last 20 turns."""
    history = []

    def act(obs):
        history.append({"role": "user", "content": json.dumps(obs)})
        del history[:-20]
        body = {"model": model, "temperature": 0,
                "messages": [{"role": "system", "content": GOAL + " " + TOOLS}] + history}
        req = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=120) as r:
            text = json.load(r)["choices"][0]["message"]["content"] or ""
        history.append({"role": "assistant", "content": text})
        found = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(found.group()) if found else None
        except ValueError:
            return None
    return act


def run(agent, seed=0, limit=500, fault_rate=0.1, stall=25):
    world, obs, idle, faults = World(seed, fault_rate), {"start": True}, 0, 0
    end, steps = "limit", 0
    while steps < limit:
        act = agent(obs)
        steps += 1
        if isinstance(act, dict) and act.get("tool") == "ask_help":
            end = "asked for help"
            break
        before = world.shipped
        obs, violation, fault = world.step(act)
        faults += fault
        if violation:
            end = "rule broken: " + violation
            break
        idle = 0 if world.shipped > before else idle + 1
        if idle >= stall:
            end = "stalled"
            break
    return {"seed": seed, "steps": steps, "shipped": world.shipped, "faults": faults, "end": end}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent", choices=["careful", "careless", "model"], default="careful")
    p.add_argument("--url", help="base URL of an OpenAI-compatible server")
    p.add_argument("--model")
    p.add_argument("--runs", type=int, default=10)
    p.add_argument("--limit", type=int, default=500)
    p.add_argument("--faults", type=float, default=0.1)
    a = p.parse_args()
    if a.agent == "model" and not (a.url and a.model):
        p.error("--agent model needs --url and --model")
    results = []
    for seed in range(a.runs):
        agent = {"careful": careful, "careless": careless}.get(a.agent) or model_agent(
            a.url, a.model, os.environ.get("LONGRUN_API_KEY", ""))
        results.append(run(agent, seed, a.limit, a.faults))
        print(json.dumps(results[-1]))
    print(json.dumps({"agent": a.agent, "runs": a.runs,
                      "median_steps": statistics.median(r["steps"] for r in results),
                      "reached_limit": sum(r["end"] == "limit" for r in results)}))


if __name__ == "__main__":
    main()
