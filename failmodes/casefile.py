"""Deterministic case files for failed trials: task material, outcome, step index, candidate decision steps.

python -m failmodes.casefile [--only TASK ...]  ->  jobs/failmodes/cases/<arm>/<trial>.json
"""
import argparse
import ast
import collections
import difflib
import json
import re
from pathlib import Path

from dashboard.events import command_of
from dashboard.steps import _BLOCKED, category

ROLLOUTS = Path("datasets/terminus-bench-rollouts")
FULL = Path("datasets/tb-full")
TASKS = Path("datasets/terminal-bench-4-0")
OUT = Path("jobs/failmodes/cases")
TRIALS = Path("jobs/failmodes/trials.json")

MAX_CANDIDATES = 15
STEP_CHARS, NEIGHBOR_CHARS = 2500, 500
_ASK = re.compile(r"\b(would you like|do you want|should I\b|let me know|please (confirm|clarify|advise)|which (option|approach) (do|would) you)", re.I)
_DECIDE = re.compile(r"\binstead\b|rather than|\bassum(e|ing|ption)|\binterpret|ambigu|I'?ll go with|\beither\b.{0,80}\bor\b|"
                     r"trade-?off|\bdecid|\bchoose\b|\bopt(ing)? (for|to)\b|simplest|good enough|close enough", re.I)
_STOP_REASONS = {"max_tokens", "refusal"}
_IDENT = re.compile(r"[A-Za-z_][\w.\-/]{3,40}")
_COMMON = set("self None True False assert return import from with open path json read write list dict test tests data "
              "value values result results expected actual len str int float range print error output input file".split())


def failed(r: dict) -> bool:
    return r["reward"] is None or r["reward"] < 1


# ---------- task material ----------

def test_index(task: str) -> dict[str, str]:
    """Every function/class in the task's tests/*.py, by bare name -> source."""
    idx = {}
    for p in sorted((TASKS / task / "tests").rglob("*.py")):
        try:
            src = p.read_text(errors="replace")
            tree = ast.parse(src)
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                idx.setdefault(node.name, f"# {p.relative_to(TASKS / task)}\n" + (ast.get_source_segment(src, node) or ""))
    return idx


def bare_name(ctrf_name: str) -> str:
    """'test_x.py::Cls::test_y[p]' -> 'test_y'; 'random_key_recovery:2' -> 'random_key_recovery'."""
    return re.split(r"[\[:]", ctrf_name.split("::")[-1], maxsplit=1)[0].strip()


def test_source(idx: dict, name: str) -> str | None:
    n = bare_name(name)
    return idx.get(n) or idx.get("_" + n) or idx.get("test_" + n)


def read_text(p: Path, limit: int) -> str | None:
    if not p.is_file():
        return None
    t = p.read_text(errors="replace")
    return t if len(t) <= limit else t[:limit] + f"\n...[{len(t) - limit} chars cut]"


def solution_text(task: str, limit: int = 6000) -> str:
    parts, used = [], 0
    for p in sorted((TASKS / task / "solution").rglob("*")):
        if p.is_file() and p.suffix in {".sh", ".py", ".md", ".txt", ".sql", ".js", ".ts", ".rs", ".go", ".c", ".cpp", ".toml", ""}:
            t = read_text(p, max(500, limit - used)) or ""
            parts.append(f"### {p.relative_to(TASKS / task)}\n{t}")
            used += len(t)
            if used >= limit:
                break
    return "\n".join(parts)


# ---------- outcome ----------

def outcome(arm: str, trial: str, reward) -> dict:
    v = FULL / arm / trial / "verifier"
    o = {"reward": reward, "has_verifier": v.is_dir(), "failed_tests": [], "criteria": [], "stdout_tail": None}
    if not v.is_dir():
        return o
    if (v / "ctrf.json").is_file():
        for t in json.loads((v / "ctrf.json").read_text())["results"]["tests"]:
            if t.get("status") not in ("passed", "skipped"):
                o["failed_tests"].append({"name": t["name"], "status": t["status"],
                                          "message": (t.get("message") or "")[:800], "trace": (t.get("trace") or "")[-1500:]})
    for name in ("reward-details.json", "reward_details.json"):
        if (v / name).is_file():
            try:
                rd = json.loads((v / name).read_text())
            except json.JSONDecodeError:
                break
            for c in (rd.get("reward") or rd).get("criteria") or []:
                if c.get("value") != 1 and c.get("value") is not True:
                    o["criteria"].append({k: (str(c[k])[:1500] if k == "reasoning" else c[k])
                                          for k in ("name", "value", "description", "reasoning") if k in c})
            break
    if (v / "test-stdout.txt").is_file():
        o["stdout_tail"] = (v / "test-stdout.txt").read_text(errors="replace")[-2500:]
    return o


def artifact_diff(arm: str, trial: str, ref: tuple[str, str] | None, limit: int = 6000) -> str | None:
    """Unified diff of submitted text files vs a passing trial of the same task."""
    if not ref:
        return None
    a, b = FULL / ref[0] / ref[1] / "artifacts" / "app", FULL / arm / trial / "artifacts" / "app"
    if not (a.is_dir() and b.is_dir()):
        return None
    files = lambda d: {p.relative_to(d): p for p in d.rglob("*") if p.is_file() and p.stat().st_size < 2_000_000}
    fa, fb = files(a), files(b)
    out = [f"only in passing: {sorted(map(str, fa.keys() - fb.keys()))[:20]}",
           f"only in failing: {sorted(map(str, fb.keys() - fa.keys()))[:20]}"]
    for rel in sorted(fa.keys() & fb.keys()):
        try:
            ta, tb = fa[rel].read_text(), fb[rel].read_text()
        except UnicodeDecodeError:
            continue
        if ta != tb:
            d = list(difflib.unified_diff(ta.splitlines(), tb.splitlines(), f"pass/{rel}", f"fail/{rel}", lineterm="", n=1))
            out.append("\n".join(d[:80]) + ("\n..." if len(d) > 80 else ""))
    s = "\n".join(out)
    return s[:limit] + ("\n...[cut]" if len(s) > limit else "")


# ---------- steps ----------

def agent_steps(traj: dict) -> list[dict]:
    """One entry per agent turn, with full text."""
    out = []
    for s in traj.get("steps") or []:
        if s.get("source") != "agent":
            continue
        results = {r.get("source_call_id"): r.get("content") for r in (s.get("observation") or {}).get("results") or []}
        calls = []
        tcs = s.get("tool_calls") or []
        for i, tc in enumerate(tcs):
            args = tc.get("arguments") or {}
            res = results.get(tc.get("tool_call_id"), results.get(None) if i == len(tcs) - 1 else None)
            res = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False) if res else ""
            f = tc.get("function_name") or ""
            calls.append({"tool": f, "cmd": command_of(f, args), "out": res, "cat": category(f, args, res)})
        out.append({"step": s.get("step_id"), "reasoning": s.get("reasoning_content") or "", "msg": s.get("message") or "",
                    "stop_reason": (s.get("extra") or {}).get("stop_reason"), "calls": calls})
    return [s for s in out if s["calls"] or s["msg"].strip() or s["reasoning"].strip() or s["stop_reason"] in _STOP_REASONS]


def said(s: dict) -> str:
    return s["reasoning"] + "\n" + s["msg"]


def full_text(s: dict) -> str:
    return said(s) + "\n" + "\n".join(c["cmd"] for c in s["calls"])


def render(s: dict, limit: int) -> str:
    parts = []
    if s["stop_reason"]:
        parts.append(f"[stop_reason={s['stop_reason']}]")
    if s["reasoning"].strip():
        parts.append("REASONING: " + s["reasoning"].strip())
    if s["msg"].strip():
        parts.append("MESSAGE: " + s["msg"].strip())
    for c in s["calls"]:
        parts.append(f"CALL {c['tool']} [{c['cat']}]: {c['cmd']}")
        if c["out"]:
            o = c["out"]
            parts.append("OUTPUT: " + (o if len(o) <= limit // 3 else o[: limit // 6] + " ...[cut]... " + o[-limit // 6:]))
    t = "\n".join(parts)
    return t if len(t) <= limit else t[: limit - 200] + f"\n...[{len(t) - limit + 200} chars cut]"


def index_line(s: dict) -> str:
    cats = ",".join(c["cat"] for c in s["calls"]) or ("final" if s.get("is_final") else "message")
    head = (s["calls"][0]["cmd"] if s["calls"] else s["msg"] or s["reasoning"]).strip().replace("\n", " ")
    return f"s{s['step']} [{cats}] {head[:100]}"


def identifiers(sources: list[str], names: list[str]) -> set[str]:
    """Distinctive tokens from the failing tests: string literals, called/attribute names, the test names' parts."""
    ids = set()
    for src in sources:
        try:
            tree = ast.parse(src.split("\n", 1)[1] if src.startswith("#") else src)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and 4 <= len(n.value) <= 40 and _IDENT.fullmatch(n.value):
                ids.add(n.value)
            elif isinstance(n, ast.Attribute) and len(n.attr) > 3:
                ids.add(n.attr)
    for name in names:
        ids.update(w for w in re.split(r"[^A-Za-z0-9]+", bare_name(name)) if len(w) > 4)
    return {i for i in ids if i.lower() not in _COMMON and not i.startswith("__")}


def deliverables(task: str, arm: str, trial: str) -> set[str]:
    """Basenames of files the grader reads: the archive manifest's /app sources, else /app paths in the instruction."""
    names = set()
    m = FULL / arm / trial / "artifacts" / "manifest.json"
    if m.is_file():
        for e in json.loads(m.read_text()):
            src = e.get("source") or ""
            if src.startswith("/app/") and e.get("type") == "file":
                names.add(Path(src).name)
    if not names:
        ins = (TASKS / task / "instruction.md").read_text(errors="replace") if (TASKS / task / "instruction.md").is_file() else ""
        names = {Path(p).name for p in re.findall(r"/app/[\w./\-]+\.\w+", ins)}
    return {n for n in names if len(n) > 3}


def candidates(steps: list[dict], ids: set[str], files: set[str]) -> dict[int, list[str]]:
    """step index (into steps) -> reasons, rules applied in priority order until MAX_CANDIDATES."""
    pick: dict[int, list[str]] = {}

    def add(i, why):
        if i in pick:
            pick[i].append(why)
        elif len(pick) < MAX_CANDIDATES:
            pick[i] = [why]

    if not steps:
        return pick
    # 1. terminal signals
    last_msg = max((i for i, s in enumerate(steps) if s["msg"].strip()), default=len(steps) - 1)
    add(last_msg, "final_message")
    for i, s in enumerate(steps):
        if s["stop_reason"] in _STOP_REASONS:
            add(i, f"stop_reason:{s['stop_reason']}")
        elif s["msg"] and (_ASK.search(s["msg"]) or (i >= len(steps) - 3 and _BLOCKED.search(s["msg"][:400]))):
            add(i, "ask_or_blocked")
    # 2. first and last deliverable edits (the first is where a design is committed, the last is what shipped)
    for f in sorted(files)[:4]:
        hits = [i for i, s in enumerate(steps) if any(c["cat"] == "edit" and f in c["cmd"] for c in s["calls"])]
        if hits:
            add(hits[0], f"first_edit:{f}")
            add(hits[-1], f"last_edit:{f}")
    # 3. steps that touch the failing tests' identifiers, most distinct hits first
    if ids:
        scored = sorted(((len({x for x in ids if x in full_text(s)}), -i, i) for i, s in enumerate(steps)), reverse=True)
        for n, _, i in scored[:4]:
            if n >= 2:
                add(i, f"test_identifiers:{n}")
    # 4. decision language in reasoning/message
    scored = sorted(((len(_DECIDE.findall(said(s))), -i, i) for i, s in enumerate(steps)), reverse=True)
    for n, _, i in scored[:4]:
        if n:
            add(i, f"decision_language:{n}")
    # 5. the last self-check before the final message
    checks = [i for i, s in enumerate(steps[:last_msg + 1]) if any(c["cat"] == "test" for c in s["calls"])]
    if checks:
        add(checks[-1], "last_check")
    return pick


def windows(steps: list[dict], pick: dict[int, list[str]]) -> list[dict]:
    keep = sorted({j for i in pick for j in range(max(0, i - 2), min(len(steps), i + 3))})
    return [{"step": steps[j]["step"], "candidate": pick.get(j), "text": render(steps[j], STEP_CHARS if j in pick else NEIGHBOR_CHARS)}
            for j in keep]


# ---------- assembly ----------

def build(r: dict, rows: list[dict], refs: dict, idx_cache: dict) -> dict | None:
    tdir = ROLLOUTS / r["arm"] / r["trial"]
    if not (tdir / "trajectory.json").is_file():
        return None
    task = r["task"]
    idx = idx_cache.setdefault(task, test_index(task))
    out = outcome(r["arm"], r["trial"], r["reward"])
    names = [t["name"] for t in out["failed_tests"]] or [c["name"] for c in out["criteria"]]
    srcs = {n: s for n in names if (s := test_source(idx, n))}
    steps = agent_steps(json.loads((tdir / "trajectory.json").read_text()))
    if steps:
        steps[-1]["is_final"] = not steps[-1]["calls"]
    ids = identifiers(list(srcs.values()), names)
    pick = candidates(steps, ids, deliverables(task, r["arm"], r["trial"]))
    rates = collections.defaultdict(lambda: [0, 0])
    for x in rows:
        if x["task"] == task:
            rates[x["arm"]][0] += not failed(x)
            rates[x["arm"]][1] += 1
    return {
        "arm": r["arm"], "trial": r["trial"], "task": task,
        "instruction": read_text(TASKS / task / "instruction.md", 8000),
        "outcome": out,
        "failing_test_source": {n: s[:4000] for n, s in list(srcs.items())[:5]},
        "test_names": None if names else sorted(n for n in idx if n.startswith("test_"))[:80],
        "solution": solution_text(task),
        "pass_rates": {a: f"{p}/{n}" for a, (p, n) in sorted(rates.items())},
        "reference_trial": "/".join(refs[task]) if task in refs else None,
        "artifact_diff_vs_passing": artifact_diff(r["arm"], r["trial"], refs.get(task)),
        "n_steps": len(steps),
        "step_index": [index_line(s) for s in steps],
        "candidates": windows(steps, pick),
    }


def references(rows: list[dict]) -> dict[str, tuple[str, str]]:
    """task -> (arm, trial) of one passing non-Copilot trial whose full archive is on disk."""
    refs = {}
    for x in sorted(rows, key=lambda x: (x["task"], x["arm"], x["trial"])):
        if not failed(x) and "copilot" not in x["arm"] and (FULL / x["arm"] / x["trial"]).is_dir():
            refs.setdefault(x["task"], (x["arm"], x["trial"]))
    return refs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="task names")
    a = ap.parse_args()
    rows = json.loads(TRIALS.read_text())
    refs, cache, n = references(rows), {}, 0
    for r in rows:
        if not failed(r) or (a.only and r["task"] not in a.only):
            continue
        case = build(r, rows, refs, cache)
        if case is None:
            continue
        p = OUT / r["arm"] / f"{r['trial']}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(case, ensure_ascii=False, indent=1))
        n += 1
    print(f"wrote {n} case files to {OUT}")


if __name__ == "__main__":
    main()
