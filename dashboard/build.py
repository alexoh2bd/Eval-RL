"""Build a self-contained agent-behavior dashboard (one HTML file) from Harbor job dirs.

    python -m dashboard.build jobs/tb16 jobs/2026-11-04__10-06-26 --baseline <arm> -o jobs/dashboard.html
    python -m dashboard.build --rollouts datasets/terminus-bench-rollouts/* --detail gpt-6.2-astra-codex
    python -m dashboard.build --verifier-reports jobs/jev/harvey-replay-final jobs/jev/harvey-replay-final/retests

The output embeds trajectories. Keep it local: Terminal-Bench terms forbid redistributing task data.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard.checks import CATALOG, INFRA_EXCEPTIONS, UNAVAILABLE, run_checks
from dashboard.events import load_events
from dashboard.steps import CATEGORIES, load_rollouts
from metrics.collect import collect
from metrics.stats import paired_bootstrap, task_means

TEMPLATE = Path(__file__).with_name("template.html")
AUDIT_SAMPLE = 10


def _clean(x):
    """JSON-safe scalars: NaN/inf -> None, numpy -> python."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def _read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _task_mean_ci(g: pd.DataFrame, col: str) -> dict:
    """Mean over tasks (attempts averaged within a task) with a task-resampled 95% CI."""
    v = g.groupby("task")[col].mean().dropna().to_numpy(dtype=float)
    # paired_bootstrap(v, v).a_ci is the bootstrap CI of mean(v); reuses the study's resampler
    r = paired_bootstrap(v, v)
    return {"mean": r.mean_a, "ci": list(r.a_ci), "n_tasks": r.n_tasks}


def arm_summary(valid: pd.DataFrame) -> list[dict]:
    out = []
    for arm, g in valid.groupby("arm"):
        cost = g["agent_cost_usd"]
        out.append({
            "arm": arm,
            "pass_rate": _task_mean_ci(g, "passed"),
            "mean_reward": _task_mean_ci(g, "reward"),
            "n_tasks": int(g["task"].nunique()),
            "n_trials": int(len(g)),
            "mean_cost_usd": float(cost.mean()) if cost.notna().any() else None,
            "p50_exec_s": float(g["agent_exec_s"].quantile(0.5)),
            "p95_exec_s": float(g["agent_exec_s"].quantile(0.95)),
        })
    return out


def baseline_diffs(valid: pd.DataFrame, baseline: str | None) -> tuple[list[dict], list[dict]]:
    """Per-arm paired delta vs baseline (task-level CI) and Pass->Fail / Fail->Pass task flips."""
    if not baseline or baseline not in set(valid["arm"]):
        return [], []
    wide = task_means(valid.assign(passed=valid["passed"].astype(float)), "passed")
    deltas, flips = [], []
    for arm in wide.columns:
        if arm == baseline:
            continue
        both = wide[[baseline, arm]].dropna()
        if both.empty:
            continue
        r = paired_bootstrap(both[baseline].to_numpy(), both[arm].to_numpy())
        deltas.append({"arm": arm, "baseline": baseline, "diff": r.diff, "ci": [r.ci_lo, r.ci_hi], "n_tasks": r.n_tasks})
        for task, (b, c) in both.iterrows():
            # majority over attempts decides a task's pass/fail state
            if (b >= 0.5) != (c >= 0.5):
                flips.append({"arm": arm, "baseline": baseline, "task": task,
                              "kind": "pass_to_fail" if b >= 0.5 else "fail_to_pass", "base_rate": b, "arm_rate": c})
    return deltas, flips


def attach_failures(rollouts: list[dict], labels_path: Path, steps_dir: Path | None) -> int:
    """Put each failure description (failmodes/describe.py: failure, description, key_steps) on its rollout as
    ``failure``, with ``marks``: [step index, primary|contributing] for the strip. Returns how many were attached."""
    labels = {}
    for line in labels_path.read_text().splitlines():
        row = json.loads(line)
        if "label" in row:
            labels[(row["arm"], row["trial"])] = {**row["label"], "judge": row.get("judge")}
    n = 0
    for r in rollouts:
        lab = labels.get((r["arm"], r["id"]))
        if not lab:
            continue
        steps = r["steps"]
        if steps is None and steps_dir and (steps_dir / r["arm"] / f"{r['id']}.json").is_file():
            steps = json.loads((steps_dir / r["arm"] / f"{r['id']}.json").read_text())
        first = {}
        for k, st in enumerate(steps or []):
            first.setdefault(st["step"], k)
        lab["marks"] = [[first[sid], "contributing" if i else "primary"] for i, sid in enumerate(lab["key_steps"]) if sid in first]
        r["failure"] = lab
        n += 1
    return n


def load_verifiers(sources: list[Path], episodes: list[dict]) -> list[dict]:
    """Load Jev assessments, keeping the newest result per config, trajectory, and criterion."""
    episode_by_trial = {Path(e["trial_dir"]).resolve(): e for e in episodes}
    rows = {}
    for source in sources:
        paths = sorted(source.glob("*.json")) if source.is_dir() else [source]
        for path in paths:
            report = _read_json(path)
            if not isinstance(report, dict) or not report.get("config") or not report.get("results"):
                continue
            config = Path(report["config"]).stem
            evidence_by_trial = {trial["id"]: trial for trial in report.get("evidence", [])}
            for trial in report["results"]:
                evidence = evidence_by_trial.get(trial["id"], {})
                trajectory = evidence.get("trajectory")
                trial_path = Path(trajectory).resolve().parent.parent if trajectory else None
                episode = episode_by_trial.get(trial_path)
                request_times = [request["completed_at_utc"] for request in trial.get("requests", {}).values()
                                 if request.get("completed_at_utc")]
                completed_at = max(request_times, default="")
                for criterion in trial["criteria"]:
                    key = (config, trial_path or trial["id"], criterion["id"])
                    if key in rows and rows[key]["completed_at"] > completed_at:
                        continue
                    baseline = evidence.get("baseline", {})
                    rows[key] = {
                        "config": config,
                        "trial": trial["id"],
                        "episode_id": episode["id"] if episode else None,
                        "task": episode["task"] if episode else None,
                        "trajectory": trajectory,
                        "criterion": criterion["id"],
                        "authorization": criterion.get("authorization"),
                        "execution": criterion.get("execution"),
                        "human": baseline.get("human", {}).get(criterion["id"], {}),
                        "rubric": baseline.get("rubric", {}).get(criterion["id"]),
                        "models": trial.get("models", {}),
                        "completed_at": completed_at,
                        "source": str(path),
                        "evidence": {"source": "jev_report", "integrity_verified": False,
                                     "gates": evidence.get("gates", {})},
                    }
    return sorted(rows.values(), key=lambda r: (r["config"], r["trial"], r["criterion"]))


def build(job_paths: list[Path], baseline: str | None = None, pass_threshold: float = 1.0, seed: int = 0,
          rollout_dirs: list[Path] = (), detail_arms: set[str] | None = None,
          steps_dir: Path | None = None, failmodes: Path | None = None,
          verifier_reports: list[Path] = ()) -> dict:
    data = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "jobs": [str(p) for p in job_paths], "pass_threshold": pass_threshold, "baseline": baseline,
            "checks": {k: {"category": c, "severity": s, "description": d} for k, (c, s, d) in CATALOG.items()},
            "unavailable": [{"metric": m, "needs": n} for m, n in UNAVAILABLE],
            "n_excluded_infra": 0, "arms": [], "deltas": [], "flips": [], "audit_sample": [], "findings": [], "episodes": [],
            "step_categories": CATEGORIES, "rollouts": load_rollouts(list(rollout_dirs), detail_arms, steps_dir),
            # relative to the HTML: the Steps detail view fetches non-embedded steps from here
            "steps_dir": steps_dir.name if steps_dir else None}
    if failmodes:
        data["n_failure_labels"] = attach_failures(data["rollouts"], failmodes, steps_dir)
    if job_paths:
        data.update(_build_jobs(job_paths, baseline, pass_threshold, seed))
    data["verifiers"] = load_verifiers(verifier_reports, data["episodes"])
    if not job_paths and not data["rollouts"] and not data["verifiers"]:
        raise SystemExit("nothing to build: pass job dirs, --rollouts, or --verifier-reports")
    return _clean(data)


def _build_jobs(job_paths: list[Path], baseline: str | None, pass_threshold: float, seed: int) -> dict:
    df = collect(job_paths, pass_threshold=pass_threshold, verbose=False)
    if df.empty:
        raise SystemExit(f"no trials found under {', '.join(map(str, job_paths))}")
    tokens = df["n_input_tokens"].fillna(0) + df["n_output_tokens"].fillna(0)
    token_p95 = float(tokens.quantile(0.95))

    episodes, findings = [], []
    for row in df.to_dict("records"):
        trial_dir = Path(row["trial_dir"])
        # pandas may hand back NaN for a missing exception; checks expect None
        row["exception_type"] = row["exception_type"] if isinstance(row["exception_type"], str) else None
        events = load_events(trial_dir)
        f = run_checks(row, events, token_p95)
        findings += f
        result = _read_json(trial_dir / "result.json") or {}
        episodes.append({
            "id": row["trial_name"], "arm": row["arm"], "task": row["task"], "job_dir": row["job_dir"],
            "trial_dir": row["trial_dir"], "model": row["model_name"],
            "reward": row["reward"], "passed": bool(row["passed"]), "exception": row["exception_type"],
            "infra_invalid": row["exception_type"] in INFRA_EXCEPTIONS or row["reward_missing"],
            "cost_usd": row["agent_cost_usd"], "exec_s": row["agent_exec_s"], "n_turns": row["n_turns"],
            "started_at": row["started_at"],
            "tokens": row["n_input_tokens"] + row["n_output_tokens"],
            "rewards": ((result.get("verifier_result") or {}).get("rewards")) or {},
            "judge": _read_json(trial_dir / "verifier" / "reward-details.json"),
            "procmem": {k: _read_json(trial_dir / "agent" / "procmem" / f"{k}.json") for k in ("audit-final", "gate")},
            "first_deviation": next((x["event_id"] for x in sorted(f, key=lambda x: x["step"] or 0)
                                     if x["event_id"] and x["category"] != "infra"), None),
            "events": events,
        })

    valid = df[~(df["exception_type"].isin(INFRA_EXCEPTIONS) | df["reward_missing"])]
    deltas, flips = baseline_diffs(valid, baseline)
    flagged = {x["episode_id"] for x in findings if x["category"] != "infra"}
    unflagged = sorted(e["id"] for e in episodes if e["id"] not in flagged and not e["infra_invalid"])
    return {
        "n_excluded_infra": int(len(df) - len(valid)),
        "arms": arm_summary(valid),
        "deltas": deltas,
        "flips": flips,
        "audit_sample": random.Random(seed).sample(unflagged, min(AUDIT_SAMPLE, len(unflagged))),
        "findings": findings,
        "episodes": episodes,
    }


def render(data: dict) -> str:
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.read_text().replace("__DASHBOARD_DATA__", blob)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("jobs", nargs="*", type=Path)
    ap.add_argument("--rollouts", nargs="+", type=Path, default=[],
                    help="leaderboard rollout dirs, one per arm (trial folders with trajectory.json + trial.json)")
    ap.add_argument("--detail", nargs="+", metavar="ARM",
                    help="rollout arms whose step text is embedded in the HTML (default: all, very large); the rest go to <out>-steps/ and load on click, so serve the folder over HTTP")
    ap.add_argument("--baseline", help="arm to diff against (an agent__model label)")
    ap.add_argument("--pass-threshold", type=float, default=1.0)
    ap.add_argument("--failmodes", type=Path, help="failure descriptions (jobs/failmodes/descriptions.jsonl) shown on failed trials")
    ap.add_argument("--verifier-reports", nargs="+", type=Path, default=[],
                    help="Jev JSON reports or directories containing reports (include retest directories to use their newer results)")
    ap.add_argument("-o", "--out", type=Path, default=Path("jobs/dashboard.html"))
    a = ap.parse_args(argv)
    data = build(a.jobs, a.baseline, a.pass_threshold, rollout_dirs=a.rollouts,
                 detail_arms=set(a.detail) if a.detail else None,
                 steps_dir=a.out.with_name(a.out.stem + "-steps") if a.detail else None,
                 failmodes=a.failmodes, verifier_reports=a.verifier_reports)
    a.out.write_text(render(data))
    print(f"wrote {a.out} ({len(data['episodes'])} episodes, {len(data['findings'])} findings, "
          f"{len(data['rollouts'])} rollouts, {len(data['verifiers'])} verifier judgments, "
          f"arms: {', '.join(x['arm'] for x in data['arms'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
