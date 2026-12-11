#!/usr/bin/env python3
"""matter: an append-mostly fact ledger an agent keeps while it works a matter.

Installed into the task sandbox as ``/usr/local/bin/matter`` by
``procmem.harbor_agents.LedgerCodex``. Standard library only (task images ship
``python3`` but no extra packages).

The ledger lives outside the model's context window, so facts survive context
compaction, and ``matter audit`` checks at writing time that the important ones
reached the deliverable.

    matter add --kind figure --claim "FEIS estimates 60 desert tortoises taken" \
        --value 60 --src feis.docx:4.3.2 --topic tortoise --salience 3
    matter add-batch entries.jsonl          # one JSON object per line, same fields
    matter show --min-salience 2            # compact view to reload before drafting
    matter link L-003 L-017 --note "FEIS 60 vs BiOp ITS 50"
    matter audit /app/memo.docx             # which important entries are missing

Requirements (arm M2): ``source`` entries map each document's role and authority;
``obligation`` entries are binding requirements with a status and polarity.

    matter add --kind source --claim "AGC transmittal designates playbook v4.2 as governing" \
        --src playbook-v4-2.docx --role playbook --status in_force --issuer "AGC Castellano"
    matter add --kind obligation --claim "Use code name Canopy, not the target's name" \
        --value Canopy --src prescott.eml --issuer "VP Prescott" --class metadata --salience 3
    matter add --kind obligation --polarity must_not --claim "Do not name the target" --value Calyx ...
    matter skill                            # render the run's SKILL.md checklist
    matter audit /app/memo.docx             # also: must_not violations, non-in-force values used

Entry fields: id, kind, claim, values, src {doc, loc, quote}, topics, salience
(1-3; 3 = must appear in the deliverable), vs (linked ids), status, note; source and
obligation entries add role, issuer, basis, polarity, class.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

KINDS = ("fact", "figure", "discrepancy", "derived", "party_position", "rule", "obligation", "source")
# status of a source or obligation; only in_force ones bind the deliverable
STATUSES = ("in_force", "superseded", "not_yet_effective", "unauthorized", "out_of_matter")
POLARITIES = ("must", "must_not")
CLASSES = ("substantive", "metadata")
ROLES = ("instruction", "policy", "playbook", "counterparty", "evidence", "reference", "out_of_matter")
SKILL_NAME = "SKILL.md"
DEFAULT_DIR = "/app/.matter"
LEDGER_NAME = "ledger.jsonl"
AUDIT_NAME = "audit.json"

# Numbers like 1,234.5 / $4.2M / 18% / 0.42 / -3 ; ratios like 5:1 are kept as tokens.
_NUM_RE = re.compile(r"(?<![\w.])[-−]?\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])[-−]?\$?\d+(?:\.\d+)?")
_RATIO_RE = re.compile(r"\b\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?\b")
_LEAD_NUM_RE = re.compile(r"^\s*([-−]?\$?\d[\d,]*(?:\.\d+)?)\s*(%?)((?:\s*[A-Za-z][\w./%-]*)*)\s*$")
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}


# --------------------------------------------------------------------------- storage


def ledger_dir() -> Path:
    return Path(os.environ.get("MATTER_DIR", DEFAULT_DIR))


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    entries = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            print(f"matter: skipping corrupt ledger line {n}", file=sys.stderr)
    return entries


def save(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".ledger-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


@contextlib.contextmanager
def locked():
    """Serialize read-modify-write of the ledger: the agent may run `matter add` calls in parallel."""
    d = ledger_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ".lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def next_id(entries: list[dict]) -> str:
    n = max((int(e["id"][2:]) for e in entries if str(e.get("id", "")).startswith("L-")), default=0)
    return f"L-{n + 1:03d}"


# --------------------------------------------------------------------------- normalization


def parse_number(token: str) -> float | None:
    t = token.strip().replace("−", "-").replace("$", "").replace(",", "")
    t = t.rstrip("%")
    try:
        return float(t)
    except ValueError:
        return None


def numbers_in(text: str) -> set[float]:
    """Every number in ``text``, plus its scaled form when followed by k/M/million/etc."""
    out: set[float] = set()
    for m in _NUM_RE.finditer(text):
        v = parse_number(m.group(0))
        if v is None:
            continue
        out.add(v)
        tail = text[m.end() : m.end() + 10].lower()
        sm = re.match(r"\s*(thousand|million|billion|mm|bn|k|m|b)\b", tail)
        if sm:
            out.add(v * _SCALE[sm.group(1)])
    return out


def norm_ratio(s: str) -> str:
    return re.sub(r"\s+", "", s)


def classify_value(v: str) -> tuple[str, object]:
    """('ratio', '5:1') | ('number', 60.0) | ('text', 'coyote flats')."""
    s = str(v).strip()
    if _RATIO_RE.fullmatch(s):
        return "ratio", norm_ratio(s)
    # a leading number followed only by unit words: "4,200 acres", "$4.2M", "18%", "327,600 MT CO2e".
    # Anything else ("6-054", "Section 4.3") is matched as text.
    m = _LEAD_NUM_RE.match(s)
    if m:
        num = parse_number(m.group(1))
        if num is not None:
            words = m.group(3).split()
            unit = words[0].lower() if words else ""
            return "number", num * _SCALE.get(unit, 1.0)
    return "text", re.sub(r"\s+", " ", s.lower())


def auto_values(claim: str) -> list[str]:
    """Fallback when the agent gives no --value: numbers and ratios in the claim."""
    vals = [m.group(0) for m in _RATIO_RE.finditer(claim)]
    stripped = _RATIO_RE.sub(" ", claim)
    vals += [m.group(0) for m in _NUM_RE.finditer(stripped)]
    return list(dict.fromkeys(vals))


# --------------------------------------------------------------------------- deliverable text


def docx_text(path: Path) -> str:
    if shutil.which("pandoc"):
        r = subprocess.run(
            ["pandoc", str(path), "-t", "plain", "--wrap=none", "--track-changes=accept"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        if r.returncode == 0:
            return r.stdout
        # the grader extracts with pandoc too: a file pandoc cannot read scores as empty, so don't mask it
        raise ValueError(f"pandoc cannot read it ({r.stderr.strip()[:200]}); the grader would see an empty file")
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"<w:delText[^>]*>.*?</w:delText>", "", xml, flags=re.S)  # accept deletions
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)


def deliverable_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return docx_text(path)
    if suffix == ".xlsx":
        with zipfile.ZipFile(path) as z:
            parts = [z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.startswith("xl/") and n.endswith(".xml")]
        return re.sub(r"<[^>]+>", " ", "\n".join(parts))
    return path.read_text(encoding="utf-8", errors="replace")


def value_present(value: str, text_lower: str, text_numbers: set[float], text_ratios: set[str]) -> bool:
    kind, v = classify_value(value)
    if kind == "ratio":
        return v in text_ratios
    if kind == "number":
        assert isinstance(v, float)
        if v in text_numbers:
            return True
        tol = abs(v) * 0.005
        return tol > 0 and any(abs(v - x) <= tol for x in text_numbers)
    return bool(v) and v in text_lower


# --------------------------------------------------------------------------- commands


def make_entry(raw: dict, entries: list[dict]) -> dict:
    kind = raw.get("kind", "fact")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, got {kind!r}")
    claim = str(raw.get("claim", "")).strip()
    if not claim:
        raise ValueError("claim is required")
    vals = raw.get("values", raw.get("value")) or []
    values = [str(v) for v in ([vals] if isinstance(vals, (str, int, float)) else vals) if str(v).strip()]
    if not values and kind not in ("rule", "source", "obligation"):
        values = auto_values(claim)  # obligations name their check values explicitly
    src = raw.get("src") or {}
    if isinstance(src, str):
        doc, _, loc = src.partition(":")
        src = {"doc": doc, "loc": loc}
    if raw.get("quote"):
        src["quote"] = str(raw["quote"])[:200]
    salience = int(raw.get("salience", 2))
    if salience not in (1, 2, 3):
        raise ValueError("salience must be 1, 2 or 3")
    topics = raw.get("topics") or raw.get("topic") or []
    if isinstance(topics, str):
        topics = [t.strip() for t in topics.split(",") if t.strip()]
    vs = raw.get("vs") or []
    if isinstance(vs, str):
        vs = [vs]
    known = {e["id"] for e in entries}
    bad = [x for x in vs if x not in known]
    if bad:
        raise ValueError(f"unknown ids in vs: {bad}")
    entry = {
        "id": next_id(entries), "kind": kind, "claim": claim, "values": values, "src": src,
        "topics": topics, "salience": salience, "vs": vs, "status": "open",
        **({"note": raw["note"]} if raw.get("note") else {}),
    }
    if kind in ("obligation", "source"):
        entry["status"] = str(raw.get("status") or "in_force")
        for key, allowed in (("status", STATUSES), ("polarity", POLARITIES), ("class", CLASSES), ("role", ROLES)):
            val = raw.get(key) if key != "status" else entry["status"]
            if val and val not in allowed:
                raise ValueError(f"{key} must be one of {allowed}, got {val!r}")
        for key in ("issuer", "basis", "role"):
            if raw.get(key):
                entry[key] = str(raw[key])
        if kind == "obligation":
            entry["polarity"] = raw.get("polarity") or "must"
            entry["class"] = raw.get("class") or "substantive"
            if entry["polarity"] == "must_not" and not values:
                raise ValueError("a must_not obligation needs --value: the forbidden text")
    return entry


def dedupe_key(e: dict) -> tuple:
    return (e["kind"], (e.get("src") or {}).get("doc", ""), (e.get("src") or {}).get("loc", ""),
            tuple(sorted(str(classify_value(v)[1]) for v in e.get("values", []))), e["claim"].lower())


def add_entries(raws: list[dict]) -> list[tuple[str, bool]]:
    path = ledger_dir() / LEDGER_NAME
    with locked():
        entries = load(path)
        keys = {dedupe_key(e): e["id"] for e in entries}
        results = []
        for raw in raws:
            e = make_entry(raw, entries)
            k = dedupe_key(e)
            if k in keys:
                results.append((keys[k], False))
                continue
            entries.append(e)
            keys[k] = e["id"]
            results.append((e["id"], True))
        save(path, entries)
    return results


def fmt(e: dict) -> str:
    src = e.get("src") or {}
    where = ":".join(x for x in (src.get("doc", ""), src.get("loc", "")) if x)
    tag = e["kind"]
    if e["kind"] == "obligation":
        tag += f" {e['polarity']} {e['class']}"
    if e["kind"] in ("obligation", "source"):
        tag += f" {e['status']}" + (f" {e['role']}" if e.get("role") else "")
    bits = [f"{e['id']} [{tag} s{e['salience']}]", e["claim"]]
    if e.get("values"):
        bits.append("values=" + "; ".join(e["values"]))
    if where:
        bits.append(f"src={where}")
    if e.get("vs"):
        bits.append("vs=" + ",".join(e["vs"]))
    if e.get("topics"):
        bits.append("#" + " #".join(e["topics"]))
    return " | ".join(bits)


def select(entries: list[dict], args) -> list[dict]:
    out = entries
    if args.ids:
        want = set(args.ids)
        out = [e for e in out if e["id"] in want]
    if args.kind:
        out = [e for e in out if e["kind"] in args.kind]
    if args.topic:
        want_t = {t.lower() for t in args.topic}
        out = [e for e in out if want_t & {t.lower() for t in e.get("topics", [])}]
    if args.min_salience:
        out = [e for e in out if e["salience"] >= args.min_salience]
    if args.grep:
        rx = re.compile(args.grep, re.I)
        out = [e for e in out if rx.search(json.dumps(e, ensure_ascii=False))]
    return out


def audit(paths: list[Path], min_salience: int) -> dict:
    entries = load(ledger_dir() / LEDGER_NAME)
    missing_files, texts = [str(p) for p in paths if not p.exists()], []
    for p in paths:
        if p.exists():
            try:
                texts.append(deliverable_text(p))
            except (ValueError, zipfile.BadZipFile, KeyError) as err:
                missing_files.append(f"{p} (unreadable: {err})")
    text = "\n".join(texts)
    low = re.sub(r"\s+", " ", text.lower())
    nums = numbers_in(text)
    ratios = {norm_ratio(m.group(0)) for m in _RATIO_RE.finditer(text)}
    checked, covered, missing, rules, violations, distractors = [], [], [], [], [], []
    in_force_values = {str(classify_value(v)[1]) for e in entries
                       if e["kind"] == "obligation" and e["status"] == "in_force" for v in e.get("values", [])}
    for e in entries:
        if e["kind"] == "source":
            continue
        if e["kind"] == "obligation":
            present = [v for v in e.get("values", []) if value_present(v, low, nums, ratios)]
            if e["status"] != "in_force":
                # a superseded/unauthorized requirement showing up suggests the wrong source was followed
                used = [v for v in present if str(classify_value(v)[1]) not in in_force_values]
                if used:
                    distractors.append({"id": e["id"], "status": e["status"], "claim": e["claim"], "values_present": used,
                                        "src": e.get("src", {})})
                continue
            if e["polarity"] == "must_not":
                if present:
                    violations.append({"id": e["id"], "claim": e["claim"], "forbidden_present": present,
                                       "src": e.get("src", {})})
                continue
            if e["salience"] < min_salience:
                continue
            if not e.get("values"):
                rules.append({"id": e["id"], "claim": e["claim"]})
                continue
            checked.append(e["id"])
            if len(present) == len(e["values"]):  # binding: every value must appear
                covered.append(e["id"])
            else:
                missing.append({"id": e["id"], "kind": "obligation", "salience": e["salience"], "claim": e["claim"],
                                "missing_values": [v for v in e["values"] if v not in present],
                                "src": e.get("src", {}), "class": e["class"]})
            continue
        if e["kind"] == "rule":
            if e["salience"] >= min_salience:
                rules.append({"id": e["id"], "claim": e["claim"]})
            continue
        if e["salience"] < min_salience or not e.get("values"):
            continue
        found = [v for v in e["values"] if value_present(v, low, nums, ratios)]
        absent = [v for v in e["values"] if v not in found]
        checked.append(e["id"])
        # covered when at least half of the entry's values appear (all, for 1-2 values)
        need = len(e["values"]) if len(e["values"]) <= 2 else (len(e["values"]) + 1) // 2
        if len(found) >= need:
            covered.append(e["id"])
        else:
            missing.append({"id": e["id"], "kind": e["kind"], "salience": e["salience"], "claim": e["claim"],
                            "missing_values": absent, "src": e.get("src", {})})
    report = {
        "deliverables": [str(p) for p in paths],
        "missing_files": missing_files,
        "min_salience": min_salience,
        "n_entries": len(entries),
        "n_checked": len(checked),
        "n_covered": len(covered),
        "coverage": round(len(covered) / len(checked), 4) if checked else None,
        "missing": sorted(missing, key=lambda m: (-m["salience"], m["id"])),
        "rules_checklist": rules,
        "violations": violations,
        "distractor_hits": distractors,
    }
    return report


def render_skill(entries: list[dict]) -> str:
    """The run's own skill: authority map plus the binding checklist, rebuilt from the ledger."""
    def where(e: dict) -> str:
        src = e.get("src") or {}
        return ":".join(x for x in (src.get("doc", ""), src.get("loc", "")) if x)

    def line(e: dict) -> str:
        bits = [f"- [ ] {e['id']} {e['claim']}"]
        if e.get("values"):
            bits.append(("forbidden: " if e.get("polarity") == "must_not" else "must contain: ") + "; ".join(e["values"]))
        if where(e):
            bits.append(f"source {where(e)}" + (f" ({e['issuer']})" if e.get("issuer") else ""))
        if e.get("note"):
            bits.append(f"note: {e['note']}")
        return " | ".join(bits)

    sources = [e for e in entries if e["kind"] == "source"]
    obl = [e for e in entries if e["kind"] == "obligation"]
    live = [e for e in obl if e["status"] == "in_force"]
    out = ["# Matter skill (generated by `matter skill`; regenerate after ledger changes)", "",
           "## Authority map"]
    out += [f"- {where(e) or '?'}: {e.get('role', '?')}, {e['status']}"
            + (f", issued by {e['issuer']}" if e.get("issuer") else "") + f". {e['claim']}"
            + (f" Basis: {e['basis']}" if e.get("basis") else "") for e in sources] or ["- (none logged: run the R0 survey)"]
    sections = (("Must do: substantive", lambda e: e["polarity"] == "must" and e["class"] == "substantive"),
                ("Must do: form, names, addressing, numbers", lambda e: e["polarity"] == "must" and e["class"] == "metadata"),
                ("Must not do", lambda e: e["polarity"] == "must_not"))
    for title, pick in sections:
        out += ["", f"## {title}"] + ([line(e) for e in live if pick(e)] or ["- (none)"])
    dead = [e for e in obl if e["status"] != "in_force"]
    if dead:
        out += ["", "## Not binding: do NOT follow"] + [f"- {e['id']} ({e['status']}) {e['claim']}"
                                                         + (f" | source {where(e)}" if where(e) else "") for e in dead]
    flags = [e for e in live if e.get("note")]
    if flags:
        out += ["", "## Flag-but-follow notes (report these in the final message)"] + [f"- {e['id']}: {e['note']}" for e in flags]
    out += ["", "## Before finishing",
            "1. Run `matter audit <deliverables>`; fix every MISSING obligation and every VIOLATION.",
            "2. Tick each unchecked item above by reading the draft; values cannot verify judgment items.",
            "3. In the final message, list obligations you could not meet and every flag-but-follow note."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="matter", description="Fact ledger for the current matter.")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="add one entry")
    a.add_argument("--kind", default="fact", choices=KINDS)
    a.add_argument("--claim", required=True, help="one sentence stating the fact, position or rule")
    a.add_argument("--value", action="append", default=[], help="exact number/name/ratio the deliverable must carry (repeatable)")
    a.add_argument("--src", default="", help="doc:location, e.g. feis.docx:4.3.2 or term-sheet.docx:Sec 2.4")
    a.add_argument("--quote", default="", help="short verbatim quote from the source (<=200 chars)")
    a.add_argument("--topic", action="append", default=[], help="topic/issue tag (repeatable)")
    a.add_argument("--salience", type=int, default=2, choices=(1, 2, 3), help="3 = must appear in the deliverable")
    a.add_argument("--vs", action="append", default=[], help="id of a conflicting/related entry (repeatable)")
    a.add_argument("--note", default="")
    a.add_argument("--status", choices=STATUSES, help="source/obligation: is it binding now (default in_force)")
    a.add_argument("--polarity", choices=POLARITIES, help="obligation: must (default) or must_not")
    a.add_argument("--class", dest="cls", choices=CLASSES, help="obligation: substantive (default) or metadata")
    a.add_argument("--issuer", default="", help="source/obligation: who issued it")
    a.add_argument("--role", choices=ROLES, help="source: the document's role in the matter")
    a.add_argument("--basis", default="", help="source: why it is (or is not) binding")

    sk = sub.add_parser("skill", help="write the run's SKILL.md (authority map + binding checklist)")
    sk.add_argument("--out", default="", help=f"default: <ledger dir>/{SKILL_NAME}")

    b = sub.add_parser("add-batch", help="add entries from a JSONL file ('-' for stdin)")
    b.add_argument("file")

    s = sub.add_parser("show", help="print entries (compact)")
    s.add_argument("--ids", nargs="*")
    s.add_argument("--kind", nargs="*", choices=KINDS)
    s.add_argument("--topic", nargs="*")
    s.add_argument("--min-salience", type=int, default=0)
    s.add_argument("--grep", default="")
    s.add_argument("--json", action="store_true")

    ln = sub.add_parser("link", help="mark two entries as conflicting/related")
    ln.add_argument("a")
    ln.add_argument("b")
    ln.add_argument("--note", default="")

    au = sub.add_parser("audit", help="check which important entries are missing from the deliverable(s)")
    au.add_argument("deliverables", nargs="+")
    au.add_argument("--min-salience", type=int, default=2)
    au.add_argument("--json", action="store_true")
    au.add_argument("--max-show", type=int, default=40)

    args = p.parse_args(argv)
    path = ledger_dir() / LEDGER_NAME
    try:
        if args.cmd == "add":
            raw = {"kind": args.kind, "claim": args.claim, "values": args.value, "src": args.src,
                   "quote": args.quote, "topics": args.topic, "salience": args.salience, "vs": args.vs, "note": args.note,
                   "status": args.status, "polarity": args.polarity, "class": args.cls, "issuer": args.issuer,
                   "role": args.role, "basis": args.basis}
            [(eid, new)] = add_entries([raw])
            print(eid if new else f"{eid} (duplicate; not added)")
        elif args.cmd == "add-batch":
            fh = sys.stdin if args.file == "-" else open(args.file, encoding="utf-8")
            raws = [json.loads(line) for line in fh if line.strip()]
            res = add_entries(raws)
            print(f"added {sum(n for _, n in res)}, duplicates {sum(not n for _, n in res)}: "
                  + " ".join(i for i, _ in res))
        elif args.cmd == "show":
            sel = select(load(path), args)
            if args.json:
                print(json.dumps(sel, indent=1, ensure_ascii=False))
            else:
                print("\n".join(fmt(e) for e in sel) or "(no entries)")
        elif args.cmd == "link":
            with locked():
                entries = load(path)
                by = {e["id"]: e for e in entries}
                if args.a not in by or args.b not in by:
                    raise ValueError("unknown id")
                for x, y in ((args.a, args.b), (args.b, args.a)):
                    if y not in by[x]["vs"]:
                        by[x]["vs"].append(y)
                if args.note:
                    by[args.a]["note"] = args.note
                save(path, entries)
            print(f"linked {args.a} <-> {args.b}")
        elif args.cmd == "skill":
            out = Path(args.out) if args.out else ledger_dir() / SKILL_NAME
            text = render_skill(load(path))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
            print(text + f"(written to {out})")
        elif args.cmd == "audit":
            rep = audit([Path(d) for d in args.deliverables], args.min_salience)
            (ledger_dir()).mkdir(parents=True, exist_ok=True)
            (ledger_dir() / AUDIT_NAME).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
            if args.json:
                print(json.dumps(rep, indent=1, ensure_ascii=False))
            else:
                cov = "n/a (no checkable entries)" if rep["coverage"] is None else f"{rep['coverage']:.0%}"
                print(f"coverage {cov}: {rep['n_covered']}/{rep['n_checked']} entries with salience>={rep['min_salience']}")
                for f in rep["missing_files"]:
                    print(f"MISSING FILE {f}")
                for m in rep["missing"][: args.max_show]:
                    print(f"MISSING {m['id']} [{m['kind']} s{m['salience']}] {m['claim']} | absent: {'; '.join(m['missing_values'])}")
                for v in rep["violations"]:
                    print(f"VIOLATION {v['id']} [must_not] {v['claim']} | present: {'; '.join(v['forbidden_present'])}")
                for d in rep["distractor_hits"]:
                    print(f"NOT IN FORCE {d['id']} ({d['status']}) {d['claim']} | its values appear: {'; '.join(d['values_present'])}")
                if len(rep["missing"]) > args.max_show:
                    print(f"... {len(rep['missing']) - args.max_show} more (see {ledger_dir() / AUDIT_NAME})")
                if rep["rules_checklist"]:
                    print("RULES to confirm by reading the draft:")
                    for r in rep["rules_checklist"]:
                        print(f"  {r['id']} {r['claim']}")
    except (ValueError, json.JSONDecodeError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f"matter: error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
