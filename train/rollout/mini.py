"""Two short decision tasks. Replaying the action prefix reconstructs the state."""

import inspect
import json
import shlex
from contextlib import contextmanager

TASKS = ("stock", "dispatch")


def advance(task, seed, actions):
    """This entire function can run in a clean Python sandbox."""
    import random

    rng = random.Random(seed)
    if task == "stock":
        rules = "Pick the cheapest supplier with at least 5 units. Use each supplier once."
        limit, metric = "units", "price"
    elif task == "dispatch":
        rules = "Pick the fastest courier with at least 5 kg capacity. Use each courier once."
        limit, metric = "capacity_kg", "minutes"
    else:
        raise ValueError(task)
    capacity = [rng.randrange(1, 5)] + rng.sample(range(5, 13), 3)
    rng.shuffle(capacity)
    choices = {
        key: {limit: count, metric: cost}
        for key, count, cost in zip("ABCD", capacity, rng.sample(range(10, 50), 4))
    }
    points = 0
    for action in actions:
        feasible = [k for k, v in choices.items() if v[limit] >= 5]
        best = min(feasible, key=lambda k: choices[k][metric])
        points += int(action == best)
        choices.pop(action, None)
    if len(actions) == 2:
        return {"reward": points / 2}
    return {"rules": rules, "remaining": choices, "round": len(actions) + 1}


@contextmanager
def environment(client, task, seed):
    """Only fixed Python and validated action letters cross the sandbox boundary."""
    if client is None:
        yield lambda actions: advance(task, seed, actions)
        return

    from daytona import CreateSandboxFromSnapshotParams

    params = CreateSandboxFromSnapshotParams(language="python", ephemeral=True, auto_stop_interval=10)
    box = client.create(params, timeout=90)
    try:
        def step(actions):
            if any(a not in ("A", "B", "C", "D", "?") for a in actions):
                raise ValueError("Invalid action")
            program = inspect.getsource(advance) + (
                "\nimport json\nprint(json.dumps(advance("
                f"{task!r}, {seed!r}, {actions!r})))"
            )
            response = box.process.exec("python3 -c " + shlex.quote(program), timeout=30)
            if response.exit_code:
                raise RuntimeError(f"Daytona tool failed in {box.id}: {response.result[:300]}")
            return json.loads(response.result)

        yield step
    finally:
        client.delete(box)
