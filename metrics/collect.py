"""Collect per-trial metrics from Harbor job directories.

One output row per trial. Agent tokens, cost and timing come from Harbor's
trial ``result.json`` (and the ATIF ``agent/trajectory.json``). Retrieval
backend usage comes from retrieval JSONL logs (one object per call:
``{ts, arm, tool, query, k, latency_ms, n_results, result_ids, backend_usage}``),
which Harbor never sees. The point is to count cost that a retrieval backend
moves off the agent's bill.

Usage:
    uv run python -m metrics.collect jobs/tb16/2026-11-04__14-56-22 --arm A0 -o out.parquet
    uv run python -m metrics.collect jobs/expA --arm-map terminus-2__claude-sonnet-5-5=A3 \
        --retrieval-log logs/nexus.jsonl --build-cost A3=12.5 -o out.csv

See metrics/README.md for the schema and the join rules.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import yaml

DEFAULT_PRICING = Path(__file__).with_name("pricing.yaml")
# Function names that look like retrieval tools (MCP tools are usually namespaced,
# e.g. "mcp__nexus__query_context"). Override with --retrieval-tool-regex.
DEFAULT_RETRIEVAL_TOOL_REGEX = r"(query_context|get_query|list_contexts|search|retriev|(^|_)rag(_|$)|memory)"
RETRIEVAL_LOG_GLOB = "retrieval*.jsonl"


# --------------------------------------------------------------------------- utils


def parse_ts(value: Any) -> datetime | None:
    """Parse an ISO string or epoch seconds/ms into an aware UTC datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        if v > 1e11:  # epoch milliseconds
            v /= 1000.0
        return datetime.fromtimestamp(v, tz=timezone.utc)
    s = str(value).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        # Harbor trial timestamps carry Z; naive values are assumed UTC.
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def seconds_between(start: Any, end: Any) -> float:
    a, b = parse_ts(start), parse_ts(end)
    if a is None or b is None:
        return math.nan
    return (b - a).total_seconds()


def timing(section: dict | None) -> tuple[Any, Any]:
    section = section or {}
    return section.get("started_at"), section.get("finished_at")


def load_json(path: Path) -> Any:
    with open(path) as f:
        return json.load(f)


def nan_if_none(x: Any) -> float:
    return math.nan if x is None else float(x)


def safe_col(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z_]+", "_", name)


# --------------------------------------------------------------------------- pricing


@dataclass
class Pricing:
    models: dict[str, dict] = field(default_factory=dict)
    backends: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None) -> "Pricing":
        if path is None or not Path(path).exists():
            return cls()
        data = yaml.safe_load(Path(path).read_text()) or {}
        return cls(models=data.get("models") or {}, backends=data.get("backends") or {})

    def model_entry(self, model_name: str | None) -> dict | None:
        if not model_name:
            return None
        if model_name in self.models:
            return self.models[model_name]
        bare = model_name.split("/", 1)[-1]
        for key, entry in self.models.items():
            if key.split("/", 1)[-1] == bare:
                return entry
        return None

    def agent_cost(self, model_name: str | None, n_in: float, n_cache: float, n_out: float):
        """Return (cost, verified) or (nan, None) when unpriced."""
        entry = self.model_entry(model_name)
        if not entry:
            return math.nan, None
        p_in, p_cache, p_out = (
            entry.get("input_per_mtok"),
            entry.get("cached_input_per_mtok"),
            entry.get("output_per_mtok"),
        )
        if p_in is None or p_out is None or any(math.isnan(x) for x in (n_in, n_out)):
            return math.nan, None
        n_cache = 0.0 if math.isnan(n_cache) else n_cache
        if p_cache is None:
            if n_cache > 0:
                return math.nan, None
            p_cache = 0.0
        uncached = max(n_in - n_cache, 0.0)
        cost = (uncached * p_in + n_cache * p_cache + n_out * p_out) / 1e6
        return cost, bool(entry.get("verified", False))

    def backend_cost(self, record: dict) -> tuple[float, bool | None]:
        """Price one retrieval call's backend_usage. Returns (cost, verified)."""
        usage = flatten_usage(record.get("backend_usage"))
        if usage.get("cost_usd") is not None:
            return float(usage["cost_usd"]), True
        # No usage quantities and a known backend -> 0; unknown backend -> unpriced.
        entry = None
        for key in (usage.get("backend"), record.get("tool"), record.get("arm")):
            if key and key in self.backends:
                entry = self.backends[key]
                break
        if entry is None:
            return math.nan, None
        parts = [
            ("input_tokens", "input_per_mtok", 1e6),
            ("output_tokens", "output_per_mtok", 1e6),
            ("embed_tokens", "embed_per_mtok", 1e6),
            ("read_units", "read_unit_usd", 1.0),
        ]
        total = 0.0
        for qty_key, price_key, scale in parts:
            qty = usage.get(qty_key)
            if not qty:
                continue
            price = entry.get(price_key)
            if price is None:
                return math.nan, None
            total += float(qty) * float(price) / scale
        return total, bool(entry.get("verified", False))


def flatten_usage(bu: Any) -> dict:
    """Normalise backend_usage variants into a flat dict.

    Accepts e.g. {"backend": "nexus", "usage": {"input_tokens": 10, "output_tokens": 2}},
    {"prompt_tokens": .., "completion_tokens": ..}, {"read_units": 5}, {"cost_usd": 0.01}.
    """
    out: dict[str, Any] = {}
    if not isinstance(bu, dict):
        return out

    def take(d: dict) -> None:
        for k, v in d.items():
            if isinstance(v, dict):
                take(v)
                continue
            lk = k.lower()
            if lk in ("input_tokens", "prompt_tokens"):
                out["input_tokens"] = out.get("input_tokens", 0) + (v or 0)
            elif lk in ("output_tokens", "completion_tokens"):
                out["output_tokens"] = out.get("output_tokens", 0) + (v or 0)
            elif lk in ("read_units", "readunits", "read_unit"):
                out["read_units"] = out.get("read_units", 0) + (v or 0)
            elif lk in ("embed_tokens", "embedding_tokens"):
                out["embed_tokens"] = out.get("embed_tokens", 0) + (v or 0)
            elif lk in ("cost_usd", "cost"):
                out["cost_usd"] = (out.get("cost_usd") or 0) + (v or 0)
            elif lk == "backend" and isinstance(v, str):
                out["backend"] = v

    take(bu)
    return out


# --------------------------------------------------------------------------- trajectory


def summarize_trajectory(path: Path, tool_re: re.Pattern, bash_re: re.Pattern | None) -> dict:
    out = {
        "n_turns": math.nan,
        "n_tool_calls": math.nan,
        "tool_counts": {},
        "n_retrieval_calls_traj": math.nan,
        "n_bash_retrieval_cmds": math.nan,
        "traj_text": "",
    }
    if not path.exists():
        return out
    try:
        traj = load_json(path)
    except (OSError, json.JSONDecodeError):
        return out
    steps = traj.get("steps") or []
    counts: Counter[str] = Counter()
    n_turns = 0
    n_bash_ret = 0
    arg_dumps: list[str] = []
    for step in steps:
        if step.get("source") != "agent" or step.get("is_copied_context"):
            continue
        if step.get("llm_call_count") == 0:
            continue
        n_turns += 1
        for tc in step.get("tool_calls") or []:
            name = tc.get("function_name") or "?"
            counts[name] += 1
            args = tc.get("arguments") or {}
            dumped = json.dumps(args, ensure_ascii=False)
            arg_dumps.append(dumped)
            if bash_re is not None and bash_re.search(dumped):
                n_bash_ret += 1
    out["n_turns"] = n_turns
    out["n_tool_calls"] = sum(counts.values())
    out["tool_counts"] = dict(counts)
    out["n_retrieval_calls_traj"] = sum(c for n, c in counts.items() if tool_re.search(n))
    out["n_bash_retrieval_cmds"] = n_bash_ret if bash_re is not None else math.nan
    out["traj_text"] = "\n".join(arg_dumps)
    return out


# --------------------------------------------------------------------------- trials


def find_trial_dirs(paths: Iterable[Path]) -> list[Path]:
    """Trial dirs are dirs whose result.json has a ``trial_name`` key."""
    found: set[Path] = set()
    for root in paths:
        root = Path(root)
        candidates = [root / "result.json"] if (root / "result.json").exists() else []
        candidates += list(root.rglob("result.json"))
        for rj in candidates:
            try:
                data = load_json(rj)
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict) and "trial_name" in data:
                found.add(rj.parent.resolve())
    return sorted(found)


def agent_label(agent_name: str | None, model_name: str | None) -> str:
    model = (model_name or "").split("/", 1)[-1]
    return f"{agent_name or '?'}__{model or '?'}"


def trial_row(
    trial_dir: Path,
    *,
    pricing: Pricing,
    pass_threshold: float,
    tool_re: re.Pattern,
    bash_re: re.Pattern | None,
    arm: str | None,
    arm_map: dict[str, str],
) -> dict:
    r = load_json(trial_dir / "result.json")
    cfg = r.get("config") or {}
    agent_cfg = cfg.get("agent") or {}
    agent_name = agent_cfg.get("name") or (r.get("agent_info") or {}).get("name")
    model_name = agent_cfg.get("model_name")
    if not model_name:
        mi = (r.get("agent_info") or {}).get("model_info") or {}
        model_name = "/".join(x for x in (mi.get("provider"), mi.get("name")) if x) or None
    label = agent_label(agent_name, model_name)
    kwargs = agent_cfg.get("kwargs") or {}
    resolved_arm = (
        arm
        or arm_map.get(label)
        or arm_map.get(agent_name or "")
        or kwargs.get("arm")
        or label
    )

    ar = r.get("agent_result") or {}
    meta = ar.get("metadata") or {}
    n_in = nan_if_none(ar.get("n_input_tokens"))
    n_cache = nan_if_none(ar.get("n_cache_tokens"))
    n_out = nan_if_none(ar.get("n_output_tokens"))
    cost = ar.get("cost_usd")
    if cost is not None:
        agent_cost, cost_source, pricing_verified = float(cost), "harbor", None
    else:
        agent_cost, pricing_verified = pricing.agent_cost(model_name, n_in, n_cache, n_out)
        cost_source = "pricing_table" if not math.isnan(agent_cost) else "missing"

    vr = r.get("verifier_result") or {}
    rewards = vr.get("rewards") or {}
    reward = rewards.get("reward")
    if reward is None and len(rewards) == 1:
        reward = next(iter(rewards.values()))
    reward_f = nan_if_none(reward)
    exc = r.get("exception_info") or {}

    t_env = timing(r.get("environment_setup"))
    t_setup = timing(r.get("agent_setup"))
    t_exec = timing(r.get("agent_execution"))
    t_ver = timing(r.get("verifier"))
    api_ms = meta.get("api_request_times_msec")

    traj = summarize_trajectory(trial_dir / "agent" / "trajectory.json", tool_re, bash_re)
    n_turns = traj["n_turns"]
    if (isinstance(n_turns, float) and math.isnan(n_turns)) and meta.get("n_episodes") is not None:
        n_turns = meta["n_episodes"]

    row = {
        "job_dir": str(trial_dir.parent),
        "job_id": cfg.get("job_id"),
        "trial_name": r.get("trial_name"),
        "trial_dir": str(trial_dir),
        "task": r.get("task_name"),
        "agent_name": agent_name,
        "model_name": model_name,
        "agent_label": label,
        "arm": resolved_arm,
        "reward": reward_f,
        "reward_missing": math.isnan(reward_f),
        # ITT: a missing reward (verifier/agent error) counts as a fail.
        "passed": (not math.isnan(reward_f)) and reward_f >= pass_threshold,
        "exception_type": exc.get("exception_type"),
        "n_input_tokens": n_in,  # Harbor: includes cache reads
        "n_cache_tokens": n_cache,
        "n_uncached_input_tokens": (n_in - n_cache) if not (math.isnan(n_in) or math.isnan(n_cache)) else n_in,
        "n_output_tokens": n_out,
        "agent_cost_usd": agent_cost,
        "agent_cost_source": cost_source,
        "agent_pricing_verified": pricing_verified,
        "started_at": r.get("started_at"),
        "finished_at": r.get("finished_at"),
        "agent_exec_started_at": t_exec[0],
        "agent_exec_finished_at": t_exec[1],
        "trial_duration_s": seconds_between(r.get("started_at"), r.get("finished_at")),
        "env_setup_s": seconds_between(*t_env),
        "agent_setup_s": seconds_between(*t_setup),
        "agent_exec_s": seconds_between(*t_exec),
        "verifier_s": seconds_between(*t_ver),
        "llm_api_time_s": (sum(api_ms) / 1000.0) if api_ms else math.nan,
        "n_turns": n_turns,
        "n_episodes": meta.get("n_episodes"),
        "n_tool_calls": traj["n_tool_calls"],
        "tool_calls_json": json.dumps(traj["tool_counts"], sort_keys=True),
        "n_retrieval_calls_traj": traj["n_retrieval_calls_traj"],
        "n_bash_retrieval_cmds": traj["n_bash_retrieval_cmds"],
        "_traj_text": traj["traj_text"],
    }
    for name, c in traj["tool_counts"].items():
        row[f"tool__{safe_col(name)}"] = c
    return row


# --------------------------------------------------------------------------- retrieval logs


def read_jsonl(path: Path) -> list[dict]:
    out = []
    with open(path) as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                print(f"warn: {path}:{i}: bad JSON line skipped", file=sys.stderr)
                continue
            if isinstance(obj, dict):
                obj["_source"] = str(path)
                out.append(obj)
    return out


@dataclass
class JoinStats:
    n_records: int = 0
    by_trial_file: int = 0
    by_trial_key: int = 0
    by_window: int = 0
    by_query_match: int = 0
    ambiguous: int = 0
    unmatched: int = 0

    def as_dict(self) -> dict:
        return self.__dict__.copy()


TRIAL_KEYS = ("trial_name", "trial", "session_id", "trial_id")


def assign_records(
    rows: list[dict], global_records: list[dict], slack_s: float
) -> tuple[dict[str, list[dict]], JoinStats]:
    """Assign retrieval-log records to trials.

    Order: (1) records from a log file inside a trial dir belong to that trial;
    (2) a record field trial_name/trial/session_id/trial_id matching a trial name;
    (3) the record ts falls in exactly one same-arm trial's agent-execution window
    (+/- slack); (4) if several windows overlap (concurrent trials), keep the trials
    whose trajectory tool-call arguments contain the record's query string. Anything
    still ambiguous or unmatched is counted and dropped.
    """
    stats = JoinStats()
    assigned: dict[str, list[dict]] = {row["trial_name"]: [] for row in rows}
    by_name = {row["trial_name"]: row for row in rows}

    # (1) per-trial log files
    for row in rows:
        for p in sorted(Path(row["trial_dir"]).rglob(RETRIEVAL_LOG_GLOB)):
            recs = read_jsonl(p)
            assigned[row["trial_name"]].extend(recs)
            stats.n_records += len(recs)
            stats.by_trial_file += len(recs)

    windows = []
    for row in rows:
        a = parse_ts(row.get("agent_exec_started_at")) or parse_ts(row.get("started_at"))
        b = parse_ts(row.get("agent_exec_finished_at")) or parse_ts(row.get("finished_at"))
        if a and b:
            windows.append((row, a.timestamp() - slack_s, b.timestamp() + slack_s))

    for rec in global_records:
        stats.n_records += 1
        key = next((rec[k] for k in TRIAL_KEYS if rec.get(k) in by_name), None)
        if key is not None:
            assigned[key].append(rec)
            stats.by_trial_key += 1
            continue
        ts = parse_ts(rec.get("ts"))
        if ts is None:
            stats.unmatched += 1
            continue
        t = ts.timestamp()
        rec_arm = rec.get("arm")
        cands = [
            row
            for row, lo, hi in windows
            if lo <= t <= hi and (rec_arm is None or str(row["arm"]) == str(rec_arm))
        ]
        if len(cands) == 1:
            assigned[cands[0]["trial_name"]].append(rec)
            stats.by_window += 1
            continue
        if not cands:
            stats.unmatched += 1
            continue
        q = rec.get("query")
        if q:
            needle = json.dumps(str(q), ensure_ascii=False)[1:-1]  # match JSON-escaped form
            narrowed = [row for row in cands if needle and needle in row.get("_traj_text", "")]
            if len(narrowed) == 1:
                assigned[narrowed[0]["trial_name"]].append(rec)
                stats.by_query_match += 1
                continue
        stats.ambiguous += 1
    return assigned, stats


def retrieval_metrics(recs: list[dict], pricing: Pricing) -> dict:
    lat = [float(r["latency_ms"]) for r in recs if r.get("latency_ms") is not None]
    usages = [flatten_usage(r.get("backend_usage")) for r in recs]
    costs = [pricing.backend_cost(r) for r in recs]
    priced = [c for c, _ in costs if not math.isnan(c)]
    unpriced = sum(1 for c, _ in costs if math.isnan(c))
    verified = [v for c, v in costs if not math.isnan(c)]
    return {
        "n_retrieval_calls_log": len(recs),
        "retrieval_latency_ms_total": sum(lat) if lat else (0.0 if not recs else math.nan),
        "retrieval_latency_ms_max": max(lat) if lat else math.nan,
        "retrieval_n_results_total": sum(int(r.get("n_results") or 0) for r in recs),
        "backend_input_tokens": sum(u.get("input_tokens", 0) for u in usages),
        "backend_output_tokens": sum(u.get("output_tokens", 0) for u in usages),
        "backend_read_units": sum(u.get("read_units", 0) for u in usages),
        "backend_cost_usd": math.nan if unpriced else float(sum(priced)),
        "backend_cost_usd_priced_part": float(sum(priced)),
        "backend_unpriced_calls": unpriced,
        "backend_pricing_verified": (all(verified) if verified else None),
        "retrieval_tools_json": json.dumps(dict(Counter(str(r.get("tool")) for r in recs)), sort_keys=True),
    }


# --------------------------------------------------------------------------- amortisation


def amortize(
    df: pd.DataFrame,
    build_costs: dict[str, float],
    mode: str,
    lifetime_queries: dict[str, float],
) -> pd.DataFrame:
    """Spread a one-off corpus build cost (curation/ingest) over an arm's queries.

    mode="queries": per-query share = cost / (lifetime queries if given, else total
    retrieval calls for that arm in this table); a trial pays share * its calls.
    mode="trials": every trial of the arm pays cost / n_trials.
    An arm with a build cost but zero logged queries falls back to "trials".
    """
    df = df.copy()
    df["amortized_build_cost_usd"] = 0.0
    df["build_cost_per_query_usd"] = math.nan
    for arm, cost in build_costs.items():
        mask = df["arm"].astype(str) == str(arm)
        if not mask.any():
            print(f"warn: build cost given for arm {arm!r} but no trials have that arm", file=sys.stderr)
            continue
        n_q = df.loc[mask, "n_retrieval_calls"].fillna(0)
        total_q = float(n_q.sum())
        if mode == "queries" and (total_q > 0 or arm in lifetime_queries):
            denom = float(lifetime_queries.get(arm, total_q))
            per_q = cost / denom if denom > 0 else math.nan
            df.loc[mask, "build_cost_per_query_usd"] = per_q
            df.loc[mask, "amortized_build_cost_usd"] = n_q * per_q
        else:
            if mode == "queries":
                print(f"warn: arm {arm!r} has no retrieval calls; amortizing build cost over trials", file=sys.stderr)
            df.loc[mask, "amortized_build_cost_usd"] = cost / int(mask.sum())
    return df


# --------------------------------------------------------------------------- main API


def collect(
    job_paths: list[Path],
    *,
    arm: str | None = None,
    arm_map: dict[str, str] | None = None,
    retrieval_logs: list[Path] | None = None,
    pricing_path: Path | None = DEFAULT_PRICING,
    pass_threshold: float = 1.0,
    retrieval_tool_regex: str = DEFAULT_RETRIEVAL_TOOL_REGEX,
    bash_retrieval_regex: str | None = None,
    build_costs: dict[str, float] | None = None,
    amortize_mode: str = "queries",
    lifetime_queries: dict[str, float] | None = None,
    join_slack_s: float = 5.0,
    verbose: bool = True,
) -> pd.DataFrame:
    pricing = Pricing.load(pricing_path)
    tool_re = re.compile(retrieval_tool_regex, re.I)
    bash_re = re.compile(bash_retrieval_regex) if bash_retrieval_regex else None
    rows = [
        trial_row(
            d,
            pricing=pricing,
            pass_threshold=pass_threshold,
            tool_re=tool_re,
            bash_re=bash_re,
            arm=arm,
            arm_map=arm_map or {},
        )
        for d in find_trial_dirs(job_paths)
    ]
    if not rows:
        raise SystemExit(f"no trial result.json found under {[str(p) for p in job_paths]}")

    global_recs: list[dict] = []
    for p in retrieval_logs or []:
        global_recs.extend(read_jsonl(Path(p)))
    assigned, jstats = assign_records(rows, global_recs, join_slack_s)
    for row in rows:
        row.update(retrieval_metrics(assigned[row["trial_name"]], pricing))
        row.pop("_traj_text", None)

    df = pd.DataFrame(rows)
    tool_cols = [c for c in df.columns if c.startswith("tool__")]
    df[tool_cols] = df[tool_cols].fillna(0).astype(int)

    # Attempt index: order of trials within (job, arm, task) by start time.
    df["_start"] = pd.to_datetime(df["started_at"], utc=True, errors="coerce", format="ISO8601")
    df = df.sort_values(["job_dir", "arm", "task", "_start", "trial_name"]).reset_index(drop=True)
    df["attempt"] = df.groupby(["job_dir", "arm", "task"]).cumcount() + 1
    df = df.drop(columns="_start")

    # Retrieval calls: prefer the logs (they carry latency/usage); fall back to
    # trajectory tool-name matches when no log is joined for a trial.
    df["n_retrieval_calls"] = df["n_retrieval_calls_log"].where(
        df["n_retrieval_calls_log"] > 0, df["n_retrieval_calls_traj"].fillna(0)
    )
    used = (df["n_retrieval_calls"] > 0)
    if bash_re is not None:
        used |= df["n_bash_retrieval_cmds"].fillna(0) > 0
    df["used_retrieval"] = used

    df = amortize(df, build_costs or {}, amortize_mode, lifetime_queries or {})
    backend = df["backend_cost_usd"].where(df["n_retrieval_calls_log"] > 0, 0.0)
    df["total_cost_usd"] = df["agent_cost_usd"] + backend + df["amortized_build_cost_usd"]
    df["cost_complete"] = df["total_cost_usd"].notna()

    if verbose:
        print(f"trials: {len(df)}  retrieval-log join: {jstats.as_dict()}", file=sys.stderr)
        if jstats.ambiguous or jstats.unmatched:
            print(
                "warn: some retrieval records could not be attributed to a trial; "
                "add trial_name/session_id to the log records to make the join exact",
                file=sys.stderr,
            )
    df.attrs["join_stats"] = jstats.as_dict()
    return df


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("arm")
    return pd.DataFrame(
        {
            "trials": g.size(),
            "tasks": g["task"].nunique(),
            "pass_rate": g["passed"].mean(),
            "reward_missing": g["reward_missing"].sum(),
            "agent_cost_usd_mean": g["agent_cost_usd"].mean(),
            "total_cost_usd_mean": g["total_cost_usd"].mean(),
            "agent_exec_s_mean": g["agent_exec_s"].mean(),
            "trial_s_mean": g["trial_duration_s"].mean(),
            "turns_mean": g["n_turns"].mean(),
            "tool_calls_mean": g["n_tool_calls"].mean(),
            "retrieval_calls_mean": g["n_retrieval_calls"].mean(),
            "uptake": g["used_retrieval"].mean(),
        }
    )


def write_table(df: pd.DataFrame, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix == ".parquet":
        df.to_parquet(out, index=False)
    elif out.suffix == ".csv":
        df.to_csv(out, index=False)
    else:
        raise SystemExit("output must end in .parquet or .csv")


def read_table(path: Path) -> pd.DataFrame:
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)


# --------------------------------------------------------------------------- CLI


def _kv_list(items: list[str] | None, cast=str) -> dict:
    out = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"expected KEY=VALUE, got {item!r}")
        k, v = item.rsplit("=", 1)
        out[k] = cast(v)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jobs", nargs="+", type=Path, help="Harbor job dir(s), or a parent dir of jobs")
    ap.add_argument("-o", "--out", type=Path, help="output .parquet or .csv")
    ap.add_argument("--config", type=Path, help="YAML with any of the options below (CLI wins)")
    ap.add_argument("--arm", help="arm label for every trial (e.g. A3)")
    ap.add_argument("--arm-map", action="append", metavar="AGENT_LABEL=ARM",
                    help="map agent label (agent__model, or agent name) to arm; repeatable")
    ap.add_argument("--retrieval-log", action="append", type=Path, default=None,
                    help="retrieval JSONL log(s); trial-local retrieval*.jsonl are always read")
    ap.add_argument("--pricing", type=Path, default=DEFAULT_PRICING)
    ap.add_argument("--pass-threshold", type=float, default=None)
    ap.add_argument("--retrieval-tool-regex", default=None)
    ap.add_argument("--bash-retrieval-regex", default=None,
                    help="regex over bash tool-call args counting as retrieval (arm A1, e.g. '/corpus')")
    ap.add_argument("--build-cost", action="append", metavar="ARM=USD",
                    help="one-off corpus build cost (curation/ingest) for an arm; repeatable")
    ap.add_argument("--amortize", choices=["queries", "trials"], default=None)
    ap.add_argument("--lifetime-queries", action="append", metavar="ARM=N",
                    help="amortize build cost over N assumed queries instead of observed ones")
    ap.add_argument("--join-slack-s", type=float, default=None)
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text()) if args.config else {}
    cfg = cfg or {}

    def pick(name, default=None):
        v = getattr(args, name)
        return v if v is not None else cfg.get(name, default)

    arm_map = {**(cfg.get("arm_map") or {}), **_kv_list(args.arm_map)}
    build_costs = {**{k: float(v) for k, v in (cfg.get("build_cost") or {}).items()},
                   **_kv_list(args.build_cost, float)}
    lifetime = {**{k: float(v) for k, v in (cfg.get("lifetime_queries") or {}).items()},
                **_kv_list(args.lifetime_queries, float)}
    logs = list(args.retrieval_log or []) + [Path(p) for p in cfg.get("retrieval_log") or []]

    df = collect(
        args.jobs,
        arm=pick("arm"),
        arm_map=arm_map,
        retrieval_logs=logs,
        pricing_path=args.pricing,
        pass_threshold=float(pick("pass_threshold", 1.0)),
        retrieval_tool_regex=pick("retrieval_tool_regex", DEFAULT_RETRIEVAL_TOOL_REGEX),
        bash_retrieval_regex=pick("bash_retrieval_regex"),
        build_costs=build_costs,
        amortize_mode=pick("amortize", "queries"),
        lifetime_queries=lifetime,
        join_slack_s=float(pick("join_slack_s", 5.0)),
    )
    with pd.option_context("display.width", 200, "display.max_columns", 30, "display.precision", 4):
        print(summarize(df).T.to_string())
    flags = {
        "agent_cost_source": df["agent_cost_source"].value_counts().to_dict(),
        "reward_missing": int(df["reward_missing"].sum()),
        "cost_incomplete": int((~df["cost_complete"]).sum()),
    }
    print(f"flags: {flags}")
    if args.out:
        write_table(df, args.out)
        print(f"wrote {len(df)} rows x {df.shape[1]} cols -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
