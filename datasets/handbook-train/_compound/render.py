"""Render the draft judge files and review tables without touching the packaged verifiers."""

import argparse
import json
import shutil
import tomllib
import uuid
from collections import Counter
from pathlib import Path

from rubrics import RUBRICS

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parent
PUBLIC = TRAIN.parent / "handbook-v1.1/tasks/hr_crestwood_university_79786c46/tests"
HEADER = """[judge]
judge = "opencode"
model = "openai/gpt-5.6-sol"
prompt_template = "prompt_template.md"
timeout = 5400
"""


def drafts():
    sources = {p.parent.name for p in (TRAIN / "_source").glob("*/spec.json")}
    if sources != RUBRICS.keys():
        raise ValueError(f"Task mismatch: {sources ^ RUBRICS.keys()}")
    # Keep the control rows identical between siblings, including their atom mappings.
    for task, suffix, expected in [
        ("02-purchasing", "-expired", {1, 2}),
        ("14-conference", "-confirm", {2, 4, 6}),
        ("17-grants", "-window", {2, 6, 9, 13}),
    ]:
        pair = zip(RUBRICS[task], RUBRICS[task + suffix], strict=True)
        changed = {i for i, (a, b) in enumerate(pair, 1) if a != b}
        if changed != expected:
            raise ValueError(f"{task} variant changed rows {changed}, expected {expected}")
    summary, sections = [], []
    outputs = {}
    ids = set()
    total = 0
    for task, rows in RUBRICS.items():
        spec = json.loads((TRAIN / "_source" / task / "spec.json").read_text())
        atoms = {a["legacy_id"]: a["description"] for a in spec["criteria"]}
        atomic_path = TRAIN / task / "tests/judge.toml"
        text = atomic_path.read_text()
        atomic = tomllib.loads(text)
        if [a["description"] for a in atomic["criterion"]] != list(atoms.values()):
            raise ValueError(f"{task} atomic judge differs from source order or wording")
        if atomic["judge"] != tomllib.loads(HEADER)["judge"]:
            raise ValueError(f"{task} judge settings differ")
        prefix = next(iter(atoms)).split("-")[0]
        lines = {line.split('legacy_id = "')[1].split('"')[0]: n
                 for n, line in enumerate(text.splitlines(), 1) if 'legacy_id = "' in line}
        if list(lines) != list(atoms):
            raise ValueError(f"{task} atomic IDs differ from source")
        total += len(atoms)
        summary.append(f"| [{task}](#{task}) | {len(atoms)} | [{len(rows)}]({task}/judge.toml) | "
                       f"{sum(r.kind == 'incorrect_behavior' for r in rows)} |")
        sections.extend([
            f"## {task}", "",
            f"[Draft judge]({task}/judge.toml) · [Atomic judge](../{task}/tests/judge.toml) · "
            f"[Request](../{task}/instruction.md) · [Seed and checks](../_source/{task}/spec.json)", "",
            "| ID | Atomic sources | Live criterion | Change beyond grouping |",
            "|---|---|---|---|",
        ])
        used = Counter()
        blocks = [HEADER]
        for i, row in enumerate(rows):
            label = f"C{i + 1:02}"
            uid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"handbook-train/compound-v1/{task}:{row.description}"))
            if uid in ids or not row.description.startswith("In `"):
                raise ValueError(f"Duplicate or unscoped criterion in {task} {label}")
            ids.add(uid)
            blocks.append(f'[[criterion]]\n# sort_order = {i}; criterion_type = "{row.kind}"\n'
                          f'name = "{uid}"\ndescription = {json.dumps(row.description, ensure_ascii=False)}\ntype = "binary"\n')
            links = []
            for number in row.atoms:
                key = f"{prefix}-{number:02}"
                used[key] += 1
                links.append(f"[{key}](../{task}/tests/judge.toml#L{lines[key]})")
            change = row.change or ("Grouped" if len(links) > 1 else "Retained")
            sections.append(f"| {label} | {', '.join(links) or 'New'} | {row.description} | {change} |")
        if used != Counter(atoms.keys()):
            raise ValueError(f"{task} requires exactly one primary mapping per atom: {used}")
        sections.append("")
        rendered = "\n".join(blocks)
        parsed = tomllib.loads(rendered)["criterion"]
        if [c["description"] for c in parsed] != [row.description for row in rows]:
            raise ValueError(f"{task} wording changed during TOML serialization")
        outputs[HERE / task / "judge.toml"] = rendered
    intro = (HERE / "intro.md").read_text().replace("{total}", str(total)).replace("{compound}", str(len(ids)))
    outputs[HERE / "README.md"] = "\n".join([intro.rstrip(), *summary, "", *sections])
    return outputs


def stage(dest):
    """Create just the five private verifier files for each task in a new directory."""
    dest.mkdir(parents=True, exist_ok=False)
    for task in RUBRICS:
        tests = dest / task / "tests"
        tests.mkdir(parents=True)
        shutil.copy2(HERE / task / "judge.toml", tests)
        for name in ("prompt_template.md", "task_prompt.txt"):
            shutil.copy2(TRAIN / task / "tests" / name, tests)
        for name in ("test.sh", "rewardkit_opencode_agent.py"):
            shutil.copy2(PUBLIC / name, tests)
        (tests / "test.sh").chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check committed files without writing them")
    parser.add_argument("--stage", type=Path, help="Stage private tests only in a new directory")
    args = parser.parse_args()
    for path, content in drafts().items():
        if args.check or args.stage:
            if not path.exists() or path.read_text() != content:
                raise SystemExit(f"Missing or stale draft: {path}")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(content)
    if args.stage:
        stage(args.stage)
    print(f"{len(RUBRICS)} tasks, {sum(map(len, RUBRICS.values()))} compound rows")
