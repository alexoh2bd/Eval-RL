"""Harbor Codex wrapper for the procedural-memory study, arm M1 (matter ledger).

Use via ``import_path`` (needs the repo root on PYTHONPATH):

    agents:
      - import_path: procmem.harbor_agents:LedgerCodex
        model_name: openai/gpt-6-luna
        kwargs: {ledger: true, audit_gate: block, compaction: ledger_aware}

Why: in the Codex baseline on harvey-labs-16 the agent read the facts the rubric
asked for, Codex auto-compacted its context (233k -> 19k tokens) and the memo was
written from the lossy summary. M1 keeps facts outside the context window and
checks their use at writing time. Three parts:

- write: the ``matter`` CLI (``procmem/matter_cli.py``) is installed in the
  sandbox; the agent logs facts, figures, discrepancies, party positions and
  in-document rules to ``/app/.matter/ledger.jsonl``.
- bridge: ``compaction`` replaces Codex's compaction prompt (``compact_prompt``)
  so the summary keeps specifics and tells the agent to reload the ledger.
- use: ``audit_gate=block`` runs ``matter audit`` on the deliverable after Codex
  exits; below ``coverage_threshold`` it resumes the same Codex session with the
  missing entries, up to ``max_gate_rounds``.

Kwargs (all optional):
  ledger              bool  install the CLI (default true)
  audit_gate          none | advise | block (default advise). ``advise`` only
                      changes nothing harness-side; the arm prompt asks for an audit.
  coverage_threshold  float in (0, 1], default 0.9
  max_gate_rounds     int, default 2
  gate_min_salience   int 1-3, entries checked by the gate (default 2)
  gate_deadline_sec   float; no new gate round starts after this many seconds of
                      run() (default 1500, i.e. 25 of the 30 min agent budget)
  compaction          default | preserve_specifics | ledger_aware (default: default)

  gate_max_turns      int, default 15; LedgerTerminus only: turn cap for each gate round

LedgerTerminus (same kwargs, plus Terminus-2's own, e.g. max_turns) runs the same arms on
open models: ``procmem.harbor_agents:LedgerTerminus``. compaction=preserve_specifics is
unsupported there; ledger_aware appends the reload instruction to Terminus-2's handoff.

Sub-arms (configs/procmem/): M1a ledger + advise, M1b ledger + block,
M1c no ledger + preserve_specifics (does better compaction alone close the gap?).

Every run copies the ledger and a final audit to ``/logs/agent/procmem/`` so they
are downloaded with the trial; gate rounds are logged there too.
"""

from __future__ import annotations

import json
import re
import shlex
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harbor.agents.installed.codex import Codex
from harbor.agents.terminus_2.terminus_2 import Terminus2
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.trajectories import Step

CLI_SOURCE = Path(__file__).with_name("matter_cli.py")
REMOTE_TOOL_DIR = "/opt/procmem"
LEDGER_DIR = "/app/.matter"
LOG_DIR = "/logs/agent/procmem"

AUDIT_GATES = ("none", "advise", "block")
COMPACTIONS = ("default", "preserve_specifics", "ledger_aware")
OWN_KWARGS = (
    "ledger", "audit_gate", "coverage_threshold", "max_gate_rounds", "gate_min_salience",
    "gate_deadline_sec", "gate_max_turns", "compaction", "start_cmd", "start_timeout_sec",
)
START_LOG = "/tmp/procmem-start.log"
# Polls each MCP URL until it answers with any HTTP status (a 4xx still means the server is up).
WAIT_FOR_URLS = """
import sys, time, urllib.error, urllib.request
deadline = time.monotonic() + float(sys.argv[1])
pending = sys.argv[2:]
while pending and time.monotonic() < deadline:
    for url in list(pending):
        try:
            urllib.request.urlopen(url, timeout=5)
            pending.remove(url)
        except urllib.error.HTTPError:
            pending.remove(url)
        except Exception:
            pass
    if pending:
        time.sleep(2)
sys.exit(1 if pending else 0)
"""

PRESERVE_SPECIFICS_PROMPT = """\
You are compacting the working history of an agent that is reviewing a set of documents \
to produce a written deliverable (a memo, markup or redline). The agent will continue from \
your summary alone, so anything you drop is lost.

Write a handoff summary that keeps, VERBATIM and with their source document and section:
- every number with its unit (amounts, counts, percentages, ratios, acreage, dates);
- every named party, person, organization, project, place and document;
- every discrepancy between sources, with BOTH values and where each comes from;
- every party's specific request, objection or proposed term (including ratios/numbers they proposed);
- every rule, guideline, playbook position or instruction that governs the deliverable;
- the deliverable's required filename(s), format and audience.
Then list what has been read, what has not, and the planned issues/sections.
Prefer dense bullet lists over prose. Do not generalize a specific figure into a vague statement."""

LEDGER_AWARE_SUFFIX = """

The agent keeps a fact ledger at /app/.matter/ledger.jsonl (the `matter` command). The \
ledger survives this compaction; your summary does not need to repeat entries already in \
it, but must list any specifics seen since the last `matter add` that are not yet logged. \
End the summary with exactly this line:
NEXT: run `matter show --min-salience 2` to reload the ledger before continuing; log any \
unlogged specifics above with `matter add` first."""

LEDGER_HANDOFF_NOTE = """

NEXT: run `matter show --min-salience 2` to reload the ledger before continuing; log any \
unlogged specifics from the summary above with `matter add` first."""

_DELIVERABLE_RE = re.compile(r"`([^`\s/]+\.(?:docx|xlsx|pptx|pdf|md|txt))`")


def deliverables_from_instruction(instruction: str, workdir: str = "/app") -> list[str]:
    """Deliverable paths named in a LAB instruction ("Output: `x.docx`" / filename list)."""
    names = list(dict.fromkeys(_DELIVERABLE_RE.findall(instruction)))
    return [f"{workdir}/{n}" for n in names]


def gate_message(report: dict, round_no: int, max_rounds: int, max_items: int = 40) -> str:
    """Continuation prompt for a resumed Codex session after a failed audit."""
    lines = [
        f"Harness audit (round {round_no} of {max_rounds}): your deliverable is missing items you "
        f"recorded in the matter ledger, or breaks a recorded obligation. Coverage is {(report.get('coverage') or 0):.0%} of entries with "
        f"salience >= {report.get('min_salience')}.",
        "",
        "For each item below, either work it into the deliverable where it belongs (with its specific "
        "values and source), or, if it truly does not belong, lower it with a note so it is not "
        "re-flagged. Keep the existing content; edit the same file(s) in place, then re-run "
        "`matter audit` on them.",
        "",
    ]
    for f in report.get("missing_files", []):
        lines.append(f"- MISSING FILE {f}: " + ("rebuild it until `pandoc <file> -t plain` succeeds." if "unreadable" in f else "produce it."))
    for m in report.get("missing", [])[:max_items]:
        src = m.get("src") or {}
        where = ":".join(x for x in (src.get("doc", ""), src.get("loc", "")) if x)
        lines.append(f"- {m['id']} [{m['kind']}] {m['claim']} (missing: {'; '.join(m['missing_values'])}"
                     + (f"; source {where}" if where else "") + ")")
    extra = len(report.get("missing", [])) - max_items
    if extra > 0:
        lines.append(f"- ... and {extra} more: run `matter audit` to see them.")
    if report.get("violations"):
        lines += ["", "These binding prohibitions are violated; remove the forbidden text (or, if the obligation "
                  "was logged wrongly, correct its status with a note):"]
        lines += [f"- {v['id']} {v['claim']} (present: {'; '.join(v['forbidden_present'])})" for v in report["violations"]]
    if report.get("distractor_hits"):
        lines += ["", "The draft carries values from requirements you marked as not in force. Check that you "
                  "followed the governing source:"]
        lines += [f"- {d['id']} ({d['status']}) {d['claim']} (present: {'; '.join(d['values_present'])})"
                  for d in report["distractor_hits"]]
    if report.get("rules_checklist"):
        lines += ["", "Also confirm the draft follows these recorded rules:"]
        lines += [f"- {r['id']} {r['claim']}" for r in report["rules_checklist"][:20]]
    return "\n".join(lines)


class LedgerMixin:
    """Agent-agnostic M1/M2 parts: kwargs, CLI install, service start, audit, gate loop, snapshot.

    Subclasses supply the agent-specific bits: ``_gate_resume`` (continue the agent with the
    gate message) and the ``run``/compaction wiring.
    """

    @classmethod
    def parse_options(cls, kwargs=None, env=None):  # harbor >= 0.25 preflights kwargs here
        raw = {k: v for k, v in dict(kwargs or {}).items() if k not in OWN_KWARGS}
        return super().parse_options(raw, env)

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        own = {k: kwargs.pop(k) for k in OWN_KWARGS if k in kwargs}
        self.ledger = bool(own.get("ledger", True))
        self.audit_gate = str(own.get("audit_gate", "advise")).lower()
        if self.audit_gate not in AUDIT_GATES:
            raise ValueError(f"audit_gate must be one of {AUDIT_GATES}, got {self.audit_gate!r}")
        if self.audit_gate == "block" and not self.ledger:
            raise ValueError("audit_gate=block needs ledger=true")
        self.coverage_threshold = float(own.get("coverage_threshold", 0.9))
        if not 0 < self.coverage_threshold <= 1:
            raise ValueError("coverage_threshold must be in (0, 1]")
        self.max_gate_rounds = int(own.get("max_gate_rounds", 2))
        self.gate_min_salience = int(own.get("gate_min_salience", 2))
        self.gate_deadline_sec = float(own.get("gate_deadline_sec", 1500))
        self.gate_max_turns = int(own.get("gate_max_turns", 15))  # terminus only: turn cap per gate round
        self.start_cmd = own.get("start_cmd")
        self.start_timeout_sec = float(own.get("start_timeout_sec", 600))
        self.compaction = str(own.get("compaction", "default")).lower()
        if self.compaction not in COMPACTIONS:
            raise ValueError(f"compaction must be one of {COMPACTIONS}, got {self.compaction!r}")
        if self.compaction == "ledger_aware" and not self.ledger:
            raise ValueError("compaction=ledger_aware needs ledger=true")
        super().__init__(logs_dir, *args, **kwargs)

    async def _ledger_setup(self, environment: BaseEnvironment) -> None:
        if self.ledger:
            await self._install_cli(environment)
        if self.start_cmd:
            await self._start_services(environment)

    async def _start_services(self, environment: BaseEnvironment) -> None:
        """Launch the task's MCP services, as HANDBOOK's own harness does, and wait until they answer."""
        await environment.exec(
            f"setsid nohup sh -c {shlex.quote(self.start_cmd)} > {START_LOG} 2>&1 < /dev/null &",
            user="root", timeout_sec=60)
        urls = [s.url for s in self.mcp_servers if getattr(s, "url", None)]
        if not urls:
            return
        res = await environment.exec(
            "python3 -c {} {} {}".format(shlex.quote(WAIT_FOR_URLS), self.start_timeout_sec,
                                         " ".join(shlex.quote(u) for u in urls)),
            timeout_sec=self.start_timeout_sec + 60)
        if res is None or res.return_code != 0:
            log = await environment.exec(f"tail -40 {START_LOG}", user="root", timeout_sec=30)
            raise RuntimeError(f"MCP services never answered at {urls}: {getattr(log, 'stdout', '') or ''}")

    async def _install_cli(self, environment: BaseEnvironment) -> None:
        probe = await environment.exec("command -v python3", timeout_sec=30)
        if probe.return_code != 0:
            raise RuntimeError("LedgerCodex: task image has no python3 for the matter CLI")
        await environment.exec(f"mkdir -p {REMOTE_TOOL_DIR}", user="root", timeout_sec=30)
        await environment.upload_file(CLI_SOURCE, f"{REMOTE_TOOL_DIR}/matter_cli.py")
        wrapper = f'#!/bin/sh\nexec python3 {REMOTE_TOOL_DIR}/matter_cli.py "$@"\n'
        owner = shlex.quote(str(environment.default_user)) if environment.default_user else ""
        await environment.exec(
            f"printf %s {shlex.quote(wrapper)} > /usr/local/bin/matter && chmod 755 /usr/local/bin/matter && "
            f"chmod -R a+rX {REMOTE_TOOL_DIR} && mkdir -p {LEDGER_DIR} {LOG_DIR}"
            + (f" && chown -R {owner} {LEDGER_DIR} {LOG_DIR}" if owner else " && chmod 777 " + f"{LEDGER_DIR} {LOG_DIR}"),
            user="root",
            timeout_sec=30,
        )

    # ------------------------------------------------------------------ audit + gate

    async def _audit(self, environment: BaseEnvironment, paths: list[str]) -> dict | None:
        if not paths:
            return None
        cmd = "matter audit --json --min-salience {} {}".format(
            self.gate_min_salience, " ".join(shlex.quote(p) for p in paths))
        res = await environment.exec(cmd, timeout_sec=180)
        if res.return_code != 0 or not res.stdout:
            self.logger.warning("matter audit failed: %s", (res.stderr or "")[:500])
            return None
        try:
            return json.loads(res.stdout)
        except json.JSONDecodeError:
            self.logger.warning("matter audit returned non-JSON output")
            return None

    async def _write_log(self, environment: BaseEnvironment, name: str, payload: dict) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / name
            local.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
            await environment.exec(f"mkdir -p {LOG_DIR}", user="root", timeout_sec=60)
            await environment.upload_file(local, f"{LOG_DIR}/{name}")

    async def _gate(self, instruction: str, environment: BaseEnvironment, context: AgentContext,
                    started: float) -> None:
        paths = deliverables_from_instruction(instruction)
        rounds: list[dict] = []
        for round_no in range(1, self.max_gate_rounds + 1):
            report = await self._audit(environment, paths)
            entry = {"round": round_no, "elapsed_sec": round(time.monotonic() - started, 1)}
            if report is None:
                entry["action"] = "skip: no deliverable names or audit failed"
                rounds.append(entry)
                break
            entry.update(coverage=report["coverage"], n_checked=report["n_checked"],
                         n_missing=len(report["missing"]), missing_files=report["missing_files"])
            violations = report.get("violations") or []
            missing_obligations = [m for m in report["missing"] if m.get("kind") == "obligation"]
            entry.update(n_violations=len(violations), n_missing_obligations=len(missing_obligations))
            if report["n_checked"] == 0 and not report["missing_files"] and not violations:
                entry["action"] = "skip: ledger has no checkable entries"
                rounds.append(entry)
                break
            # binding obligations block on any miss; ordinary facts only on the coverage threshold
            if (not report["missing_files"] and not violations and not missing_obligations
                    and (report["coverage"] or 0) >= self.coverage_threshold):
                entry["action"] = "pass"
                rounds.append(entry)
                break
            if time.monotonic() - started > self.gate_deadline_sec:
                entry["action"] = "skip: past gate_deadline_sec"
                rounds.append(entry)
                break
            entry["action"] = "resume"
            rounds.append(entry)
            await self._write_log(environment, "gate.json", {"rounds": rounds})
            await self._gate_resume(gate_message(report, round_no, self.max_gate_rounds), round_no, environment, context)
        await self._write_log(environment, "gate.json", {"rounds": rounds})

    async def _snapshot(self, instruction: str, environment: BaseEnvironment) -> None:
        """Copy the ledger and a final audit into the downloaded logs (never fails the trial)."""
        try:
            await environment.exec(
                f"mkdir -p {LOG_DIR} && cp {LEDGER_DIR}/ledger.jsonl {LOG_DIR}/ledger.jsonl 2>/dev/null; "
                f"cp {LEDGER_DIR}/SKILL.md {LOG_DIR}/SKILL.md 2>/dev/null || true",
                timeout_sec=60)
            final = await self._audit(environment, deliverables_from_instruction(instruction))
            if final is not None:
                await self._write_log(environment, "audit-final.json", final)
        except Exception as exc:  # noqa: BLE001 - diagnostics only
            self.logger.warning("procmem snapshot failed: %s", exc)

    async def _gate_resume(self, message: str, round_no: int, environment: BaseEnvironment,
                           context: AgentContext) -> None:
        raise NotImplementedError


class LedgerCodex(LedgerMixin, Codex):
    """Harbor's Codex plus the M1 matter ledger, compaction prompt and audit gate."""

    @staticmethod
    def name() -> str:
        return "ledger-codex"

    def compact_prompt(self) -> str | None:
        if self.compaction == "preserve_specifics":
            return PRESERVE_SPECIFICS_PROMPT
        if self.compaction == "ledger_aware":
            return PRESERVE_SPECIFICS_PROMPT + LEDGER_AWARE_SUFFIX
        return None

    def _build_effective_config(self, openai_base_url: str | None = None) -> dict[str, Any]:
        config = super()._build_effective_config(openai_base_url)
        prompt = self.compact_prompt()
        if prompt is not None:
            config["compact_prompt"] = prompt
        return config

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._ledger_setup(environment)

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        if getattr(self, "_resume", False):  # a gate round re-enters run() through resume()
            return await super().run(instruction, environment, context)
        started = time.monotonic()
        try:
            await super().run(instruction, environment, context)
            if self.ledger and self.audit_gate == "block":
                await self._gate(instruction, environment, context, started)
        finally:
            if self.ledger:
                await self._snapshot(instruction, environment)

    async def _gate_resume(self, message, round_no, environment, context) -> None:
        # keep each pass's event stream; run() tees the resumed pass over codex.txt
        await environment.exec(
            f"cp /logs/agent/{self._OUTPUT_FILENAME} {LOG_DIR}/codex.pass{round_no - 1}.txt || true",
            timeout_sec=60)
        await self.resume(message, environment, context)


class LedgerTerminus(LedgerMixin, Terminus2):
    """Terminus-2 plus the M1/M2 ledger, audit gate and ledger-aware handoff (open-model arms).

    The gate re-enters Terminus-2's own agent loop on the same chat after it confirms
    task_complete, which is the equivalent of Codex ``resume``. ``max_turns`` bounds the first
    pass; each gate round gets ``gate_max_turns`` more. ``compaction=preserve_specifics`` is not
    supported: Terminus-2 builds its summary prompt inline.
    """

    @staticmethod
    def name() -> str:
        return "ledger-terminus"

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        super().__init__(logs_dir, *args, **kwargs)
        if self.compaction == "preserve_specifics":
            raise ValueError("LedgerTerminus supports compaction default or ledger_aware only")
        self._in_gate = False

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._ledger_setup(environment)

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        self._environment, self._instruction, self._started = environment, instruction, time.monotonic()
        await super().run(instruction, environment, context)

    async def _run_agent_loop(self, initial_prompt: str, chat: Any, original_instruction: str = "") -> None:
        if self._in_gate:
            return await super()._run_agent_loop(initial_prompt, chat, original_instruction)
        try:
            await super()._run_agent_loop(initial_prompt, chat, original_instruction)
            if self.ledger and self.audit_gate == "block":
                await self._gate(self._instruction, self._environment, self._context, self._started)
        finally:
            if self.ledger:
                await self._snapshot(self._instruction, self._environment)

    async def _gate_resume(self, message, round_no, environment, context) -> None:
        prior, cap = self._n_episodes, self._max_episodes
        self._trajectory_steps.append(Step(
            step_id=len(self._trajectory_steps) + 1, timestamp=datetime.now(timezone.utc).isoformat(),
            source="user", message=message, extra={"procmem": "gate", "round": round_no}))
        self._max_episodes = min(cap, self.gate_max_turns)
        self._pending_completion = False  # the loop returned on a confirmed task_complete
        self._in_gate = True
        try:
            await self._run_agent_loop(message, self._chat, self._instruction)
        finally:
            self._in_gate, self._max_episodes = False, cap
            self._n_episodes += prior  # the loop restarts its episode counter

    async def _summarize(self, chat, original_instruction, session):
        handoff, refs = await super()._summarize(chat, original_instruction, session)
        if self.compaction == "ledger_aware":
            handoff += LEDGER_HANDOFF_NOTE
        return handoff, refs
