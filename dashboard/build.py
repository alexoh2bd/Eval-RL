"""Build a self-contained agent-behavior dashboard (one HTML file) from Harbor job dirs.

    python -m dashboard.build jobs/tb16 jobs/2026-11-04__10-06-26 --baseline <arm> -o jobs/dashboard.html
    python -m dashboard.build --rollouts datasets/terminus-bench-rollouts/* --detail gpt-6.2-astra-codex
    python -m dashboard.build --verifier-reports jobs/jev/harvey-replay-final jobs/jev/harvey-replay-final/retests
    python -m dashboard.build --verifier-reports jobs/jev/criteria-1.2/scored jobs/jev/criteria-1.2/previews \
        --verifier-cases configs/jev-trajectory-verifiers/harvey-1.2-cases.toml \
        --label-configs configs/jev-trajectory-verifiers/harvey-1.2/*.toml
    python -m dashboard.serve <the html>   # needed to save labels from the Label tab

The output embeds trajectories. Keep it local: Terminal-Bench terms forbid redistributing task data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from dashboard.checks import CATALOG, INFRA_EXCEPTIONS, UNAVAILABLE, run_checks
from dashboard.events import load_events
from dashboard.steps import CATEGORIES, load_rollouts
from metrics.collect import collect
from metrics.stats import paired_bootstrap, task_means
from procmem.jev_verifier import automatic_evidence, file_evidence, load_config, packet_sha256, prepare, step_evidence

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


_WRITES = (r"cat\s*>{1,2}\s*['\"]?([\w./-]+)", r"\btee\s+(?:-a\s+)?([\w./-]+)",
           r"\*\*\* (?:Add|Update) File: ([\w./-]+)", r">{1,2}\s*([\w./-]+\.(?:md|txt|py|json|jsonl|csv|html))\b")
_OPENS = r"""(?:Document|ZipFile|open)\(\s*['"]([^'"]+\.(?:docx|xlsx|pptx))"""
_SAVES = r"""\.save\(\s*['"]([^'"]+\.(?:docx|xlsx|pptx|pdf))"""


def excerpt_label(step: dict, selection: dict) -> str:
    """Plain-language name for one piece of trajectory evidence, e.g. 'Builds memo.docx (step 21)'."""
    where = f" (step {selection['step']})"
    part = selection["part"]
    if part == "message":
        return "Agent's message" + where
    if part == "observation":
        return "Command output" + where
    calls = step.get("tool_calls") or []
    call = calls[selection.get("index", 0)] if part == "tool_input" and calls else {}
    args = call.get("arguments") or {}
    text = args.get("input", args.get("cmd", args.get("keystrokes"))) if part == "tool_input" else json.dumps(calls)
    text = text if isinstance(text, str) else ""
    if re.search(r"\bmatter\s+(?:add|add-batch|link)\b", text):
        return "Ledger entry" + where
    if re.search(r"\bmatter\s+(?:audit|show|skill)\b", text):
        return "Ledger check" + where
    saved = re.findall(_SAVES, text)
    if saved:
        return f"Builds {Path(saved[-1]).name}" + where
    for pattern in _WRITES:
        m = re.search(pattern, text)
        if m:
            name = Path(m.group(1)).name
            return (f"Writes script {name}" if name.endswith(".py") else f"Writes {name}") + where
    opened = re.findall(_OPENS, text)
    if opened:
        return f"Inspects {Path(opened[-1]).name}" + where
    if re.match(r"\s*(?:cat|head|tail|sed -n|grep|less|pandoc|python3? -c .*print)\b", text):
        return "Reads files" + where
    return "Command" + where


def _verifier_config(path: str, cache: dict) -> dict:
    """A Jev config with criteria and trials keyed by id, and its root ({} parts if the config is gone)."""
    if path not in cache:
        try:
            config = load_config(Path(path))
            root = Path(path).resolve().parent / config.get("root", ".")
        except (OSError, ValueError, KeyError):
            config, root = {}, None
        cache[path] = {"config": config, "root": root,
                       "criteria": {c["id"]: c for c in config.get("criteria", [])},
                       "trials": {t["id"]: t for t in config.get("trials", [])}}
    return cache[path]


def _sources(cfg: dict) -> dict:
    """Reference excerpts per gate: what the governing documents say."""
    out = {}
    for gate, gate_config in (cfg["config"].get("gates") or {}).items():
        items = []
        for selection in gate_config.get("references", []):
            try:
                location, text = file_evidence(cfg["root"], selection)
            except (OSError, ValueError):
                continue
            name = Path(selection["file"]).name
            items.append({"label": "Task instruction" if name == "instruction.md" else name,
                          "location": location, "text": text})
        out[gate] = items
    return out


def _trial_excerpts(cfg: dict, trial_id: str, steps_cache: dict) -> dict:
    """The text Jev was shown from one trial, per gate, with a plain label for each piece."""
    trial = cfg["trials"].get(trial_id)
    if not trial or cfg["root"] is None:
        return {}
    path = cfg["root"] / trial["trajectory"]
    if path not in steps_cache:
        data = _read_json(path) or {}
        steps_cache[path] = {s["step_id"]: s for s in data.get("steps", [])}
    steps, out = steps_cache[path], {}
    for gate in ("authorization", "execution"):
        gate_config = cfg["config"].get("gates", {}).get(gate, {})
        if "auto_artifacts" in gate_config or "auto_steps" in gate_config:
            out[gate] = [
                {"label": location.split(" matching /", 1)[0], "location": location, "text": text}
                for location, text in automatic_evidence(cfg["root"], trial["trajectory"], steps, gate_config)
            ]
            continue
        selection = trial.get(gate) or {}
        items = []
        for item in selection.get("steps", []):
            try:
                location, text = step_evidence(steps, item)
            except (KeyError, IndexError, ValueError, TypeError):
                continue
            items.append({"label": excerpt_label(steps[item["step"]], item), "location": location, "text": text})
        for item in selection.get("files", []):
            try:
                location, text = file_evidence(cfg["root"], item)
            except (OSError, ValueError):
                continue
            items.append({"label": f"File {Path(item['file']).name}", "location": location, "text": text})
        out[gate] = items
    return out


def _run_label(trial_path: Path | None) -> dict:
    """Which agent, model, arm and job produced a trial, from its Harbor result.json and job path."""
    result = _read_json(trial_path / "result.json") if trial_path else None
    if not isinstance(result, dict):
        return {}
    info = result.get("agent_info") or {}
    parts = trial_path.parts
    job = "/".join(parts[parts.index("jobs") + 1:-1]) if "jobs" in parts else trial_path.parent.name
    agent, model = info.get("name"), ((info.get("model_info") or {}).get("name") or "").split("/")[-1]
    # procmem arms live in job dirs named m1b, m2, m1b-qwen...; a plain agent is the M0 control
    arm = next((m.group(1).upper() for p in job.split("/") if (m := re.match(r"(m\d[a-z]?)(?:-|$)", p))),
               "M0" if agent in ("codex", "terminus-2") else agent)
    return {"agent": agent, "model": model, "arm": arm, "column": f"{model} {arm}".strip(),
            "job": job, "task": (result.get("task_name") or "").split("/")[-1] or None}


def _canvas(config: str) -> tuple[str, str]:
    slug = re.sub(r"^(?:jev-(?:harvey-)?|draft-)", "", config)
    slug = re.sub(r"-C-?\d+$", "", slug, flags=re.IGNORECASE)
    name = {"epa": "EPA concessions", "epa-concessions": "EPA concessions", "nda": "NDA review",
            "nda-metadata": "NDA metadata", "ica": "ICA markup", "tsa": "TSA review",
            "feis": "FEIS"}.get(slug, slug.replace("-", " ").capitalize())
    return name, re.sub(r"[^A-Za-z]", "", name)[:4].upper()


def load_cases(paths: list[Path]) -> dict:
    """Hand-written criterion reviews (conflict, ground truth, per-trial for/against), keyed version/config/criterion."""
    cases = {}
    for path in paths:
        data = tomllib.loads(path.read_text())
        version = str(data.get("criteria_version", "1.1"))
        for case in data.get("cases", []):
            trials = {t["id"]: t for t in case.get("trials", [])}
            for trial in trials.values():
                bad = {g: v for g, v in (trial.get("human") or {}).items() if g != "note" and v not in ("passed", "failed")}
                if bad:
                    raise ValueError(f"{path}: {case['config']} {trial['id']}: human labels must be passed or failed, got {bad}")
            cases[f"{version}/{case['config']}/{case['criterion']}"] = {**case, "trials": trials}
    return cases


def load_verifiers(sources: list[Path], episodes: list[dict], cases: dict | None = None) -> tuple[list[dict], dict]:
    """Load Jev reports by criteria version, preferring scored rows over dry runs.

    The returned evidence text uses versioned source and trial keys. A row's
    ``stale`` lists gates whose recomputed locations differ from the report.
    """
    episode_by_trial = {Path(e["trial_dir"]).resolve(): e for e in episodes}
    rows, configs, steps_cache = {}, {}, {}
    cases = cases or {}
    texts = {"sources": {}, "trials": {}, "cases": cases}
    for source in sources:
        paths = sorted(source.glob("*.json")) if source.is_dir() else [source]
        for path in paths:
            report = _read_json(path)
            if not isinstance(report, dict) or not report.get("config"):
                continue
            preview = report.get("dry_run") is True
            if not preview and not report.get("results"):
                continue
            # Configs lost their draft- prefix when renamed; strip it so old and new reports of one criterion merge.
            config = re.sub(r"^draft-", "", Path(report["config"]).stem)
            cfg = _verifier_config(report["config"], configs)
            version = str(report.get("criteria_version") or cfg["config"].get("criteria_version") or "1.1")
            canvas, canvas_id = _canvas(config)
            source_key = f"{version}/{config}"
            if source_key not in texts["sources"] and cfg["config"]:
                texts["sources"][source_key] = _sources(cfg)
            evidence_by_trial = {trial["id"]: trial for trial in report.get("evidence", [])}
            trials = report.get("results", [])
            if preview:
                trials = [
                    {"id": trial_id, "criteria": [{"id": key} for key in cfg["criteria"]]}
                    for trial_id in evidence_by_trial
                ]
            for trial in trials:
                evidence = evidence_by_trial.get(trial["id"], {})
                trajectory = evidence.get("trajectory")
                trial_path = Path(trajectory).resolve().parent.parent if trajectory else None
                episode = episode_by_trial.get(trial_path)
                request_times = [request["completed_at_utc"] for request in trial.get("requests", {}).values()
                                 if request.get("completed_at_utc")]
                completed_at = max(request_times, default="")
                run = _run_label(trial_path)
                notes = {gate: (cfg["trials"].get(trial["id"], {}).get(gate) or {}).get("evidence_note")
                         for gate in ("authorization", "execution")}
                excerpts = _trial_excerpts(cfg, trial["id"], steps_cache)
                text_key = f"{version}/{config}/{trial['id']}{'/preview' if preview else ''}"
                if excerpts:
                    texts["trials"][text_key] = excerpts
                recorded = evidence.get("gates", {})
                stale = [gate for gate, items in excerpts.items() if gate in recorded
                         and [i["location"] for i in items] != recorded[gate].get("trial_evidence")]
                for criterion in trial["criteria"]:
                    key = (version, config, trial_path or trial["id"], criterion["id"])
                    if key in rows:
                        previous = rows[key]
                        if (preview and not previous["preview"]) or previous["completed_at"] > completed_at:
                            continue
                    baseline = {} if preview else evidence.get("baseline", {})
                    case_key = f"{version}/{config}/{criterion['id']}"
                    case_trial = cases.get(case_key, {}).get("trials", {}).get(trial["id"], {})
                    rows[key] = {
                        "config": config,
                        "criteria_version": version,
                        "canvas": canvas,
                        "canvas_id": canvas_id,
                        "trial": trial["id"],
                        "episode_id": episode["id"] if episode else None,
                        "task": ((episode.get("task") or "").split("/")[-1] if episode else run.get("task")),
                        "run": run,
                        "criterion_text": {k: v for k, v in cfg["criteria"].get(criterion["id"], {}).items()
                                           if k in ("instruction", "expected_authorization", "authorization", "execution")},
                        "trajectory": trajectory,
                        "criterion": criterion["id"],
                        "authorization": criterion.get("authorization"),
                        "execution": criterion.get("execution"),
                        "human": baseline.get("human", {}).get(criterion["id"]) or case_trial.get("human", {}),
                        "case_key": case_key if case_key in cases else None,
                        "rubric": baseline.get("rubric", {}).get(criterion["id"]),
                        "models": trial.get("models", {}),
                        "completed_at": completed_at,
                        "source": str(path),
                        "source_key": source_key,
                        "preview": preview,
                        "text_key": text_key if excerpts else None,
                        "evidence": {"source": "dry_run" if preview else "jev_report", "integrity_verified": False,
                                     "gates": recorded, "stale": stale,
                                     "gaps": evidence.get("unscorable_gates", {}),
                                     "notes": {g: n for g, n in notes.items() if n}},
                    }
    return sorted(rows.values(), key=lambda r: (r["config"], r["criterion"], r["run"].get("column", ""), r["trial"])), texts


def load_label_queue(paths: list[Path], cases: dict, texts: dict) -> list[dict]:
    """Criteria to hand-label, in the order given, with the evidence Jev would get from the config as it is now.

    Runs are ordered by a hash of their id and carry no model, arm or score, so the page can label them blind.
    """
    queue, configs, steps_cache = [], {}, {}
    for path in dict.fromkeys(paths):
        cfg = _verifier_config(str(path), configs)
        if not cfg["config"]:
            raise SystemExit(f"cannot read label config {path}")
        version, config = str(cfg["config"].get("criteria_version", "1.1")), path.stem
        canvas, canvas_id = _canvas(config)
        source_key = f"{version}/{config}/label"
        texts["sources"][source_key] = _sources(cfg)
        runs = []
        for trial in sorted(prepare(cfg["config"], cfg["root"], []),
                            key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest()):
            text_key = f"{version}/{config}/{trial['id']}/label"
            texts["trials"][text_key] = _trial_excerpts(cfg, trial["id"], steps_cache)
            runs.append({"trial": trial["id"], "text_key": text_key,
                         "packets": {gate: packet_sha256(batch) for gate, batch in trial["gates"].items()}})
        for key, criterion in cfg["criteria"].items():
            case_key = f"{version}/{config}/{key}"
            queue.append({"criteria_version": version, "config": config, "criterion": key, "canvas": canvas,
                          "canvas_id": canvas_id, "source_key": source_key, "runs": runs,
                          "case_key": case_key if case_key in cases else None,
                          "criterion_text": {k: criterion.get(k) for k in
                                             ("instruction", "expected_authorization", "authorization", "execution")}})
    return queue


def build(job_paths: list[Path], baseline: str | None = None, pass_threshold: float = 1.0, seed: int = 0,
          rollout_dirs: list[Path] = (), detail_arms: set[str] | None = None,
          steps_dir: Path | None = None, failmodes: Path | None = None,
          verifier_reports: list[Path] = (), verifier_cases: list[Path] = (),
          label_configs: list[Path] = ()) -> dict:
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
    cases = load_cases(verifier_cases)
    data["verifiers"], data["verifier_text"] = load_verifiers(verifier_reports, data["episodes"], cases)
    data["label_queue"] = load_label_queue(label_configs, cases, data["verifier_text"])
    if not job_paths and not data["rollouts"] and not data["verifiers"] and not data["label_queue"]:
        raise SystemExit("nothing to build: pass job dirs, --rollouts, --verifier-reports or --label-configs")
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
    ap.add_argument("--verifier-cases", nargs="+", type=Path, default=[],
                    help="criterion review TOML (conflict, ground truth, per-trial for/against, hand labels) shown on the criterion page")
    ap.add_argument("--label-configs", nargs="+", type=Path, default=[],
                    help="Jev verifier configs whose runs appear on the Label tab, in labeling order (repeats are ignored)")
    ap.add_argument("-o", "--out", type=Path, default=Path("jobs/dashboard.html"))
    a = ap.parse_args(argv)
    data = build(a.jobs, a.baseline, a.pass_threshold, rollout_dirs=a.rollouts,
                 detail_arms=set(a.detail) if a.detail else None,
                 steps_dir=a.out.with_name(a.out.stem + "-steps") if a.detail else None,
                 failmodes=a.failmodes, verifier_reports=a.verifier_reports,
                 verifier_cases=a.verifier_cases, label_configs=a.label_configs)
    a.out.write_text(render(data))
    print(f"wrote {a.out} ({len(data['episodes'])} episodes, {len(data['findings'])} findings, "
          f"{len(data['rollouts'])} rollouts, {len(data['verifiers'])} verifier rows, "
          f"arms: {', '.join(x['arm'] for x in data['arms'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
