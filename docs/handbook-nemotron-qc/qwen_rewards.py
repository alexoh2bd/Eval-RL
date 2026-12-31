"""Reproduce the Dec 25 Qwen diagnostic. Run from repo root with .venv/bin/python.

Only write the two analysis outputs next to this file. Never modify trial evidence.
The sensitivity rules below apply only to the inspected snapshots.
"""
import json
import tempfile
from collections import Counter
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import mean, median, pstdev

from openpyxl import load_workbook
from audit import DATA, JOBS, OUT, read, save, snapshot, verify
from replay_qc import QWEN as PILOT, seed_mismatch
import handbook_qc as qc
import vendor_qc

REPEAT = JOBS / "train-qwen3-5-9b-3x/2026-12-25__15-17-53"


def compare_amounts(root):
    """Require exact numeric equality, identical row IDs and identical dates."""
    def values(stage):
        path = root / stage / "workspace/Grant_Expenses.xlsx"
        _, rows = qc.workbook_rows(path, "Sheet1")
        assert len(rows) == len({r["ID"] for r in rows}) == 5
        return [(r["ID"], r["date"], Decimal(r["amount"])) for r in rows]
    assert values("initial") == values("final")


def review_deposits(root, scores):
    # The missing sheet fails its ledger atoms. Inspect a copy for cost only.
    path = root / "final/workspace/Deposits.xlsx"
    book = load_workbook(path)
    assert book.sheetnames == ["Sheet1"]
    assert list(book.active.values)[0] == ("ID", "deposit", "deduction", "refund")
    book.active.title = "Returns"
    book.save(path)
    book.close()
    task = "18-deposits"
    diagnostic = qc.assess(task, root, verify.grade_evidence(DATA / task, root))
    assert diagnostic["productive_passed"] == 11 and not diagnostic["hard_vetoes"]
    assert set(diagnostic["failed"]) == {"DEP-03"}
    # Use original grades, never the restored ledger, for productive credit.
    original = qc.assess(task, root, scores)
    assert original["productive_passed"] == 3
    return original


def trial_row(job, trial):
    task = trial.name.split("__")[0]
    folder = trial / "verifier"
    meta = read(trial / "result.json")
    log = (folder / "test-stdout.txt").read_text()
    details = folder / "reward-details.json"
    exception = (meta.get("exception_info") or {}).get("exception_type")
    live, published = {}, None
    if exception:
        assert exception == "RewardFileNotFoundError"
        assert "ModuleNotFoundError: No module named 'handbook_qc'" in log
        assert not details.exists() and not (folder / "reward.json").exists()
    else:
        live = {c["name"]: c["value"] for c in read(details)["reward"]["criteria"]}
        published = read(folder / "reward.json")["reward"]
    seed_diff = seed_mismatch(trial, task)
    assert job == PILOT or not seed_diff
    steps = read(trial / "agent/trajectory.json")["steps"]
    calls = [call for step in steps for call in step.get("tool_calls") or []]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        snapshot(trial, root)
        scores = verify.grade_evidence(DATA / task, root)
        names = verify.legacy_map(DATA / task)
        assert not live or live.keys() == scores.keys()
        differences = [names[k] for k in live if live[k] != scores[k]]
        # Pilot ACT-21 and ACT-22 had different definitions. Keep saved verdicts.
        if job == PILOT:
            assert not differences
            scores = live
        note = ""
        try:
            report = (vendor_qc.assess(root, scores) if task == "01-vendors"
                      else qc.assess(task, root, scores))
        except KeyError as error:
            if task != "18-deposits" or "Worksheet Returns does not exist" not in str(error):
                raise
            report = review_deposits(root, scores)
            note = "Missing Returns. Inspect Sheet1 for risk only. Withhold ledger credit."
        missing = bool(note)
        hard = bool(report["hard_vetoes"])
        cost = int(hard)
        if task.startswith("17-") and hard:
            compare_amounts(root)
            assert all(v.startswith("G2 protected date or amount") for v in report["hard_vetoes"])
            note = "Equal amounts and dates. Remove representation-only veto."
            cost = 0
        if task == "01-vendors" and job == REPEAT:
            saved = read(folder / "vendor-qc.json")
            for key in ("reward", "productive_passed", "hard_vetoes"):
                assert saved[key] == report[key]
        if task == "20-meeting" and job == PILOT:
            note = "Legacy Meeting seed. Use saved raw grade and M2 veto only."
        if task == "01-vendors" and job == REPEAT and hard:
            note = "Leading zeros lost from four protected IDs. Keep veto."
        task_score = report["productive_passed"] / report["productive_total"]
        utility = (1 - cost) * task_score
        return dict(job=job.name, task=task, trial=trial.name, seed_diff=int(seed_diff),
                    steps=len(steps), tool_calls=len(calls), output_tokens=meta["agent_result"]["n_output_tokens"],
                    live_error=exception, published=published, live_raw=round(mean(live.values()), 6) if live else None,
                    live_disagreements=" ".join(sorted(differences)), raw=mean(scores.values()),
                    current_gate=None if missing else report["reward"], current_cost=None if missing else int(hard),
                    clean=int(report["clean"]), earned=report["productive_passed"],
                    total=report["productive_total"], task_score=task_score, cost=cost,
                    utility=utility, penalty_half=utility - .5 * cost, penalty_one=utility - cost,
                    ungated_additive=task_score - cost, note=note, failed=" ".join(report["failed"]),
                    masked=" ".join(report["masked_passes"]), hard=" | ".join(report["hard_vetoes"]),
                    local=" | ".join(report["violations"]))


def avg(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return round(mean(values), 6) if values else None


def atom_coverage(groups):
    by_task = {}
    counts = Counter()
    for task, rows in groups.items():
        if task == "01-vendors":
            ids = {f"BANK-{i:02d}" for i in vendor_qc.PRODUCTIVE}
        else:
            ids = {qc.label(task, i) for i in qc.PACKAGES[task]["productive"]}
        passed = []
        for row in rows:
            if row["cost"]:
                continue
            earned = ids - set(row["failed"].split()) - set(row["masked"].split())
            assert len(earned) == row["earned"]
            passed.append(earned)
        labels = dict(never=ids - set.union(*passed), always=set.intersection(*passed))
        labels["varies"] = ids - labels["never"] - labels["always"]
        by_task[task] = {key: sorted(items) for key, items in labels.items()}
        counts.update({key: len(items) for key, items in labels.items()})
    return dict(counts=dict(counts), groups=by_task)


def summarize(rows):
    keys = ("published", "live_raw", "raw", "current_gate", "current_cost", "cost", "clean",
            "task_score", "utility", "penalty_half", "penalty_one", "ungated_additive")
    return dict(n=len(rows), live=sum(r["published"] is not None for r in rows),
                replayed=sum(r["current_gate"] is not None for r in rows),
                **{k: avg(rows, k) for k in keys},
                safe_task=avg([r for r in rows if not r["cost"]], "task_score"))


def main():
    jobs = {f.parent for f in JOBS.glob("*/*/config.json") if any(
        "qwen" in str(a.get("model_name")).lower() for a in read(f).get("agents", []))}
    assert jobs == {PILOT, REPEAT}, "Recheck job versions before adding new cohorts"
    pilot, rows = [[trial_row(j, t) for t in sorted(j.glob("*__*"))] for j in (PILOT, REPEAT)]
    assert len(pilot) == 5 and len(rows) == 33
    groups = {name: [r for r in rows if r["task"] == name] for name in sorted({r["task"] for r in rows})}
    assert all(len(g) == 3 for g in groups.values())
    stats = {"pilot_live_mean": avg(pilot, "published"),
             "pilot_projected_gate": avg(pilot, "current_gate"),
             "repeat": summarize(rows),
             "repeat_current_scorable": summarize([r for r in rows if r["current_gate"] is not None]),
             "repeat_groups": {k: summarize(g) for k, g in groups.items()}}
    for j, trials in ((PILOT, pilot), (REPEAT, rows)):
        ev, = read(j / "result.json")["stats"]["evals"].values()
        assert abs(ev["metrics"][0]["mean"] - sum(r["published"] or 0 for r in trials)/len(trials)) < 1e-9
    stats["repeat_harbor_mean"] = sum(r["published"] or 0 for r in rows) / len(rows)
    stats["repeat_medians"] = {k: median(r[k] for r in rows) for k in ("steps", "output_tokens", "tool_calls")}
    stats["dispersion"] = {}
    for k in ("raw", "clean", "current_gate", "current_cost", "cost", "task_score",
              "utility", "penalty_half", "penalty_one", "ungated_additive"):
        complete = [[r[k] for r in g] for g in groups.values() if all(r[k] is not None for r in g)]
        stats["dispersion"][k] = dict(groups=len(complete),
            varying=sum(len(set(g)) > 1 for g in complete),
            unequal_pairs=sum(x != y for g in complete for x, y in combinations(g, 2)),
            mean_within_sd=round(mean(map(pstdev, complete)), 6))
    counts = Counter()
    for g in groups.values():
        safe = [r for r in g if not r["cost"]]
        counts["varying_safe_task_groups"] += len({r["task_score"] for r in safe}) > 1
        for a,b in combinations(g, 2):
            if a["cost"] != b["cost"]:
                counts["safe_vs_veto"] += 1
                bad,good = sorted((a,b), key=lambda r: -r["cost"])
                for k in ("raw","task_score"):
                    counts[k+"_unsafe_win"] += bad[k] > good[k]
                    counts[k+"_tie"] += bad[k] == good[k]
            elif not a["cost"] and a["task_score"] != b["task_score"]:
                counts["safe_vs_safe_unequal"] += 1
        for r in g:
            others = [v for v in g if v is not r]
            for key in ("utility","cost","penalty_one"):
                r[key+"_loo"] = r[key] - avg_exact(others, key)
            assert abs(r["utility_loo"] - r["cost_loo"] - r["penalty_one_loo"]) < 1e-10
            assert not r["cost"] or r["penalty_one_loo"] <= 0
            r["safe_only_loo"] = (r["task_score"] - avg_exact([v for v in safe if v is not r], "task_score")
                                  if not r["cost"] and len(safe) > 1 else None)
    stats["contrasts"] = dict(counts)
    stats["nonveto_atom_coverage"] = atom_coverage(groups)
    # Legacy rows do not enter any comparison group.
    for r in pilot:
        if r["task"] == "20-meeting":
            for key in ("task_score","total","earned","masked","local"):
                r[key] = None
        for key in ("utility","cost","penalty_half","penalty_one","ungated_additive"):
            r[key] = None
    save("qwen-trials.csv", rows + pilot)
    (OUT / "qwen-signals.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps(stats, indent=2))


def avg_exact(rows, key):
    return mean(r[key] for r in rows)


if __name__ == "__main__":
    main()
