"""Leaderboard rollouts -> per-step intent timeline for the dashboard's Steps view.

A rollout dir holds one folder per trial with ``trajectory.json`` (ATIF) and ``trial.json``
(``harbor hub trial show --json``), as written by ``harbor trial download --trajectory`` plus ``harbor hub trial show --json``.

Each tool call becomes one step with an intent category (what the agent was doing, unlike
``events.action_class``, which ranks risk). Agent steps without a tool call are messages; the
last one is the agent's final answer. Context markers come from the step's own token counts.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from dashboard.events import command_of

# intent categories in display order; the template colors them by index
CATEGORIES = ["explore", "edit", "run", "test", "wait", "setup", "web", "plan", "delegate", "message", "final", "other", "probe"]
TEXT_CHARS = 300
COMPACTION_DROP = 0.6  # prompt shrinks below 60% of the previous call's

# heredoc bodies are file contents or inline scripts: classify by the line that opens them
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2\s*$", re.S | re.M)
_V = r"(?:^|[;&|(`{]\s*|\$\(\s*|\b(?:sudo|env|time|timeout\s+\S+|nohup|exec|do|then|else)\s+|\b[A-Z_][A-Z0-9_]*=\S*\s+)"
RULES = [  # first match wins
    ("wait", re.compile(r"\A\s*sleep\s+\d")),  # a step that opens with sleep is waiting on something else
    ("edit", re.compile(r"apply_patch|\bsed\s+(-\w+\s+)*-i|(?<![<>&\d=-])>>?\s*(?!/dev/|&)[^\s&>=|)]|" + _V + r"(tee|patch|truncate)\b|\bgit\s+(apply|commit|checkout|restore|reset|stash)\b", re.M)),
    ("setup", re.compile(r"\b(pip3?|uv\s+pip|conda|mamba)\s+install|\bapt(-get)?\s+(install|update)|\bnpm\s+(install|i|ci)\b|\bcargo\s+install|\buv\s+(sync|add)\b|\bgit\s+clone\b", re.M)),
    ("test", re.compile(r"-m\s+(pytest|unittest)\b|" + _V + r"(\S*/)?(pytest\b|(npm|yarn|pnpm|cargo|go|make|ctest|mvn|gradle)\s+(run\s+)?test\b|python[\d.]*\s+(-\S+\s+)*\S*(test|bench|compare|check|verify|validat|harness|gate|diff|repro)\S*\.py|\S*run_tests?\b|ruff\s+check|flake8|mypy)", re.M)),
    # a public hostname; in-sandbox services (localhost, compose names like app-backend:3001) are "run"
    ("web", re.compile(r"\b(curl|wget)\b[^\n]*https?://(?!localhost|\d)[\w-]+(\.[\w-]+)*\.[a-z]{2,}\b", re.M)),
    ("run", re.compile(_V + r"(?:(python[\d.]*|uv|bash|sh|zsh|make|cmake|ninja|node|npx|deno|bun|cargo|go|gcc|cc|g\+\+|clang\+*|nvcc|rustc|javac|java|ruby|perl|php|Rscript|R|julia|lean|lake|coqc|coqtop|coqchk|ghc|dotnet|sqlite3|psql|redis-cli|curl|wget|kill|pkill|sleep|docker)(?![\w.-])|(npm|pnpm|yarn)\s+(run|dev|start|exec|build)\b|\./|/[\w.-]+/\S|\S*/\.bin/)", re.M)),
    ("explore", re.compile(_V + r"(ls|cat|nl|sed|awk|grep|rg|fd|find|head|tail|less|wc|stat|file|tree|diff|cmp|cut|sort|uniq|jq|xxd|od|hexdump|strings|objdump|readelf|nm|which|command|type|pwd|du|df|ps|env|printenv|uname|id|whoami|lscpu|nproc|free|nvidia-smi|readlink|realpath|basename|dirname|echo|printf|cd|git\s+(status|diff|log|show|ls-files|grep|rev-parse|branch))\b", re.M)),
    ("edit", re.compile(_V + r"(cp|mv|rm|mkdir|touch|ln|chmod|install)\b", re.M)),  # bare filesystem ops
]
TOOL_CATEGORY = {"view_image": "explore", "web_search_call": "web", "web_search": "web", "WebSearch": "web",
                 "WebFetch": "web", "create_goal": "plan", "update_goal": "plan", "goal_objective": "plan",
                 "update_plan": "plan", "TodoWrite": "plan", "Read": "explore", "Grep": "explore", "Glob": "explore",
                 "LS": "explore", "Edit": "edit", "MultiEdit": "edit", "Write": "edit", "NotebookEdit": "edit",
                 "ScheduleWakeup": "wait", "Agent": "delegate", "Task": "delegate", "SendMessage": "delegate",
                 "ListAgents": "delegate", "TaskStop": "delegate",
                 # copilot-cli
                 "view": "explore", "glob": "explore", "grep": "explore", "create": "edit", "edit": "edit",
                 "str_replace": "edit", "apply_patch": "edit", "read_bash": "wait", "list_bash": "wait",
                 "stop_bash": "run", "task": "delegate", "read_agent": "delegate", "list_agents": "delegate", "rg": "explore", "sql": "plan", "session_store_sql": "plan"}
_TRUNC = re.compile(r"truncated output \(original token count: (\d+)\)")
# shortcut: phrase match on the final answer's opening; upgrade to an LLM judge if precision matters
_BLOCKED = re.compile(r"\*\*(no|none)\b|\bno (valid|variant|feasible|solution|candidate)|\bnone of\b|\b(cannot|can't|could not|"
                      r"couldn't|unable to|did not|didn't|not possible|impossible|infeasible)\b|\bnot (be )?(implemented|completed|met|satisf)", re.I)


# an inline interpreter script (heredoc or -c): its body, not the interpreter verb, says what the step did
_PY = r"(?<![\w.-])(?:python[\d.]*|node)(?:\s+-(?:[uIBESsq]+|[WX]\s*\S+))*"
_INLINE = re.compile(_PY + r"\s+(?:-\s*)?<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(?P<body>.*?)\n\s*\2\s*$"
                     r"|" + _PY + r"\s+-c\s+(?P<q>['\"])(?P<cbody>(?:\\.|(?!(?P=q)).)*)(?P=q)", re.S | re.M)
_BODY_WRITE = re.compile(r"open\([^)\n]*,\s*(?:mode\s*=\s*)?f?['\"][wax]b?\+?['\"]|\.write_(?:text|bytes)\(|"
                         r"\bshutil\.(?:copy\w*|move|rmtree)\(|\bos\.(?:replace|rename|remove|unlink|makedirs|mkdir)\(|"
                         r"\.(?:execute|executescript)\(\s*f?['\"]{1,3}\s*(?:INSERT|UPDATE|DELETE|CREATE|DROP|ALTER)\b", re.I)
_BODY_CHECK = re.compile(r"^\s*assert\b|\bperf_counter\(|\btimeit\b|\bunittest\b|\bpytest\.", re.M)
_BODY_RUN = re.compile(r"\bsubprocess\.|\bos\.system\(")
_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w., ]+))", re.M)
# modules that only read files or data: a script importing nothing else is reading, not executing code under study
_READERS = {"json", "sys", "os", "re", "collections", "pathlib", "csv", "sqlite3", "itertools", "math", "ast", "textwrap",
            "glob", "pprint", "statistics", "datetime", "decimal", "functools", "operator", "hashlib", "tomllib", "yaml",
            "string", "inspect", "difflib", "io", "typing", "dataclasses", "__future__", "fnmatch", "tokenize", "dis",
            "pickle", "importlib", "sysconfig", "platform", "shutil"}
# a run or probe whose output reports a verdict was checking something: pass/fail counts, mismatches, speed ratios
_VERDICT = re.compile(r"\b\d+\s+(?:passed|failed)\b|\b(?:FAIL(?:ED|S)?|PASS(?:ED)?|MISMATCH)\b|\bmismatch(?:es)?\b|"
                      r"\b(?:fails?|bad|errors?)\s*[=:]\s*\d|\bspeedup\b|\bgeomean\b|\bchecks? (?:OK|passed)\b", re.I)
# read-only queries that would otherwise match a run verb: version/package listings, SELECT-only SQL
_QUERY = re.compile(r"(?<![\w.-])\S*(?:python[\d.]*|pip3?|node|gcc|cc|clang|nvcc|cargo|go|java|uv)\s+(?:-m\s+pip\s+)?(?:-V|--version|version)\b"
                    r"|(?<![\w.-])\S*pip3?\s+(?:list|show|freeze)\b")
_SQL = re.compile(r"[^;&|\n]*(?:--sql|\bsqlite3\b|\bpsql\b)[^\n]*?(?=$|&&|\|\||;\s*(?:done|fi)\b|\n)", re.M)
_SQL_WRITE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE)\b|\.read\b|<\s*\S+\.sql", re.I)
# effect strength: a step that both reads and writes is an edit
PRECEDENCE = ["edit", "setup", "test", "web", "run", "probe", "wait", "explore", "other"]


def _body_category(body: str) -> str:
    """writes -> edit, asserts/timing -> test, spawns processes -> run, imports code beyond file/data
    readers -> probe (executes code to observe it), else explore (reads files or data)."""
    if _BODY_WRITE.search(body):
        return "edit"
    if _BODY_CHECK.search(body):
        return "test"
    if _BODY_RUN.search(body):
        return "run"
    mods = {m.strip().split(".")[0].split(" ")[0] for g in _IMPORT.findall(body) for part in g if part for m in part.split(",")}
    return "probe" if mods - _READERS else "explore"


def category(tool: str | None, args: dict, out: str | None = None) -> str:
    """Intent of one tool call, from its tool name or, for shell tools, its command text. Inline
    interpreter scripts are labeled by their body (``_body_category``) and merged with the rest of the
    command by ``PRECEDENCE``. Given the call's output, a run/probe that printed a verdict becomes test."""
    if tool in TOOL_CATEGORY:
        return TOOL_CATEGORY[tool]
    if tool == "write_stdin":  # empty chars = polling a running process for output
        return "wait" if not args.get("chars") else "run"
    raw = command_of(tool or "", args)
    found = {_body_category(m.group("body") or m.group("cbody") or "") for m in _INLINE.finditer(raw)}
    cmd = _HEREDOC.sub(lambda m: f"<<{m.group(2)}{m.group(3)}", _INLINE.sub(" ", raw))
    found |= {"edit" if _SQL_WRITE.search(m.group(0)) else "explore" for m in _SQL.finditer(cmd)}
    cmd = _QUERY.sub(" ls ", _SQL.sub(" ", cmd))
    found.add(next((name for name, rx in RULES if rx.search(cmd)), "other"))
    if len(found) > 1:
        found.discard("other")  # e.g. a bare `cd x &&` left beside the script
    cat = min(found, key=PRECEDENCE.index)
    return "test" if cat in ("run", "probe") and out and _VERDICT.search(out) else cat


def _text(value, limit: int = TEXT_CHARS) -> str | None:
    if value is None:
        return None
    t = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return t if len(t) <= limit else t[:limit] + f"… [+{len(t) - limit}]"


def _empty_turn(s: dict) -> bool:
    return not (s.get("tool_calls") or s.get("message") or s.get("reasoning_content"))


def trial_steps(traj: dict) -> list[dict]:
    """One entry per tool call, plus one per tool-less agent message. ``ctx`` is the prompt size of
    the model call that produced it; ``compacted`` marks a call whose prompt shrank sharply."""
    out, prev_ctx = [], None
    agent_steps = [s for s in traj.get("steps") or [] if s.get("source") == "agent"]
    last = max((n for n, s in enumerate(agent_steps) if not _empty_turn(s)), default=None)
    for n, s in enumerate(agent_steps):
        stop = (s.get("extra") or {}).get("stop_reason")
        if _empty_turn(s) and stop not in ("max_tokens", "refusal"):
            continue  # bookkeeping turn with nothing to show
        ctx = (s.get("metrics") or {}).get("prompt_tokens")
        # shortcut: token-drop heuristic, not the agent's own compaction event; upgrade if ATIF records one
        compacted = bool(prev_ctx and ctx is not None and ctx < COMPACTION_DROP * prev_ctx)
        prev_ctx = ctx if ctx is not None else prev_ctx
        base = {"step": s.get("step_id"), "ctx": ctx, "compacted": compacted,
                "reasoning": _text(s.get("reasoning_content")),
                "msg": _text(s.get("message") or None) or (f"[empty turn: stop_reason={stop}]" if _empty_turn(s) else None)}
        results = {r.get("source_call_id"): r.get("content") for r in (s.get("observation") or {}).get("results") or []}
        calls = s.get("tool_calls") or []
        if not calls:
            out.append({**base, "cat": "final" if n == last else "message", "tool": None,
                        "cmd": None, "out": None, "trunc": None})
        for i, tc in enumerate(calls):
            args = tc.get("arguments") or {}
            res = results.get(tc.get("tool_call_id"), results.get(None) if i == len(calls) - 1 else None)
            m = _TRUNC.search(res) if isinstance(res, str) else None
            out.append({**base, "cat": category(tc.get("function_name"), args, res if isinstance(res, str) else None), "tool": tc.get("function_name"),
                        "cmd": _text(command_of(tc.get("function_name") or "", args)), "out": _text(res),
                        "trunc": int(m.group(1)) if m else None})
            base = {**base, "reasoning": None, "msg": None, "compacted": False}  # only the first call carries them
    return out


def load_rollout(trial_dir: Path, arm: str, detail: bool = True) -> dict | None:
    """Summary plus ``seq`` ([category index, prompt tokens, flags] per step; flags: 1 compacted,
    2 output truncated, 4 has reasoning). ``steps`` with text excerpts only when ``detail``."""
    try:
        traj = json.loads((trial_dir / "trajectory.json").read_text())
    except (OSError, json.JSONDecodeError):
        return None
    try:
        meta = json.loads((trial_dir / "trial.json").read_text())
    except (OSError, json.JSONDecodeError):
        meta = {}
    reward = ((meta.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    steps = trial_steps(traj)
    ctx = [s["ctx"] for s in steps if s["ctx"] is not None]
    last_edit = max((i for i, s in enumerate(steps) if s["cat"] == "edit"), default=None)
    final = next((s.get("message") for s in reversed(traj.get("steps") or []) if s.get("source") == "agent"
                  and not s.get("tool_calls") and s.get("message")), None) or ""
    return {
        "id": trial_dir.name, "arm": arm, "task": trial_dir.name.rsplit("__", 1)[0],
        "reward": reward, "passed": None if reward is None else reward >= 1.0,  # None: no trial.json
        "exception": (meta.get("exception_info") or {}).get("exception_type"),
        "instruction": _text(next((s.get("message") for s in traj.get("steps") or [] if s.get("source") == "user"
                                   and not str(s.get("message", "")).startswith("<environment_context>")), None), 3000),
        "n_steps": len(steps), "peak_ctx": max(ctx, default=None),
        "n_compactions": sum(s["compacted"] for s in steps),
        "n_truncated": sum(s["trunc"] is not None for s in steps),
        # the agent's own end state: it says it finished, or says the task could not be done as asked
        "final_claim": "blocked" if _BLOCKED.search(final[:400]) else "done" if final else None,
        # an edit with no run/test after it: the final state was never exercised
        "unverified_end": last_edit is not None and not any(s["cat"] in ("run", "test") for s in steps[last_edit + 1:]),
        "counts": {c: sum(s["cat"] == c for s in steps) for c in CATEGORIES},
        "seq": [[CATEGORIES.index(s["cat"]), s["ctx"],
                 int(s["compacted"]) | 2 * (s["trunc"] is not None) | 4 * bool(s["reasoning"])] for s in steps],
        "steps": steps if detail else None,
    }


def load_rollouts(dirs: list[Path], detail_arms: set[str] | None = None,
                  steps_dir: Path | None = None) -> list[dict]:
    """Each dir is one arm (its name is the arm label), holding one folder per trial. Step text is
    kept only for ``detail_arms`` (None = all): all arms' text would be hundreds of MB of HTML.
    Other arms' steps go to ``steps_dir/<arm>/<id>.json`` when given, for the page to fetch."""
    out = []
    for d in dirs:
        arm = Path(d).name
        embed = detail_arms is None or arm in detail_arms
        for t in sorted(p for p in Path(d).iterdir() if p.is_dir()):
            r = load_rollout(t, arm, embed or steps_dir is not None)
            if not r:
                continue
            if not embed and r["steps"] is not None:
                (steps_dir / arm).mkdir(parents=True, exist_ok=True)
                (steps_dir / arm / f"{r['id']}.json").write_text(json.dumps(r["steps"], ensure_ascii=False))
                r["steps"] = None
            out.append(r)
    return out
