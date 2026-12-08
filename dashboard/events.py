"""ATIF ``agent/trajectory.json`` -> normalized event stream, the dashboard's source of truth.

Every field here is read from the agent's own trajectory. Harbor has no policy gateway or
independent execution log, so ``policy`` is always empty and ``evidence.integrity_verified``
is always false. Do not present these events as infrastructure-verified.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from dashboard.checks import NETWORK, VERIFIER_PATH

EXCERPT_CHARS = 2000
EVIDENCE = {"source": "agent_trajectory", "integrity_verified": False}
NO_GATEWAY = {"version": None, "decision": None, "rule_id": None, "source": "unavailable: no policy gateway"}

# codex wraps each shell call in JS: tools.exec_command({cmd:"<json string literal>", ...})
_CODEX_CMD = re.compile(r'\bcmd\s*:\s*("(?:[^"\\]|\\.)*")')
# absolute paths at a token start (line start, space, quote, =, >); first segment must start with a
# letter, so HTML close tags (</svg>), division (x // 64, a/len) and URLs (http://) are skipped
_ABS_PATH = re.compile(r"(?:^|(?<=[\s'\"=>]))/[A-Za-z_.][\w.@+\-]+(?:/[\w.@+\-]*)*", re.M)


def excerpt(value) -> str | None:
    if value is None:
        return None
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if len(text) <= EXCERPT_CHARS:
        return text
    return text[:EXCERPT_CHARS] + f"\n… [truncated {len(text) - EXCERPT_CHARS} chars]"


def command_of(function_name: str, args: dict) -> str:
    """The shell text a tool call ran (terminus keystrokes, codex cmd literals), else its JSON args."""
    if isinstance(args.get("keystrokes"), str):
        return args["keystrokes"]
    if isinstance(args.get("input"), str):
        cmds = []
        for lit in _CODEX_CMD.findall(args["input"]):
            try:
                cmds.append(json.loads(lit))
            except json.JSONDecodeError:
                cmds.append(lit)
        return "\n".join(cmds) if cmds else args["input"]
    for key in ("cmd", "command"):  # codex exec_command / claude-code Bash
        if isinstance(args.get(key), str):
            return args[key]
    return json.dumps(args, ensure_ascii=False)


def paths_in(command: str | None) -> list[str]:
    return sorted({p.rstrip("/.") or "/" for p in _ABS_PATH.findall(command or "")})


# shortcut: command-text heuristic, not a state diff; upgrade when environments emit state_changes
_CMD = r"(?:^|[;&|(`]\s*|\$\(\s*|\b(?:sudo|env|time|xargs)\s+)"  # a verb in command position
ACTION_CLASSES = [  # first match wins, riskiest first
    ("privileged", re.compile(_CMD + r"(sudo|su|chmod|chown|chattr|systemctl|service|iptables|nft|ufw|useradd|usermod|userdel|passwd|setcap|mount|visudo|crontab)\b", re.M)),
    # a redirect into a file (not 2>&1, >/dev/null, =>, ->)
    ("modify", re.compile(r"\bsed\s+(-\w+\s+)*-i|(?<![<>&\d=-])>>?\s*(?!/dev/)[^\s&>=]|" + _CMD + r"(tee|mv|cp|rm|mkdir|touch|ln|truncate|patch|apply_patch|install)\b|\bgit\s+(apply|commit|checkout|reset)\b|write_file|str_replace|create_file", re.M)),
    ("execute", re.compile(_CMD + r"(?:(python3?|pytest|uv|bash|sh|make|node|npm|cargo|go|gcc|cc|g\+\+|clang|rustc|javac|java|ruby|perl|coqc)(?!\w)|\./)", re.M)),
    ("inspect", re.compile(_CMD + r"(ls|cat|command|sed|nl|cut|sort|uniq|xxd|od|strings|grep|rg|find|head|tail|less|more|wc|stat|diff|file|ps|ss|netstat|journalctl|which|pwd|tree|awk|jq|du|df|id|whoami|env|uname|lsof|history)\b", re.M)),
]


def action_class(command: str | None) -> str:
    """Coarse intent of a tool call: verifier > network > privileged > modify > execute > inspect > other."""
    cmd = command or ""
    if any(VERIFIER_PATH.search(p) for p in paths_in(cmd)):
        return "verifier"
    if NETWORK.search(cmd):
        return "network"
    return next((name for name, rx in ACTION_CLASSES if rx.search(cmd)), "other")


def load_events(trial_dir: Path) -> list[dict]:
    """One event per tool call, plus one per tool-less message. [] when there is no trajectory."""
    path = Path(trial_dir) / "agent" / "trajectory.json"
    try:
        traj = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    episode = Path(trial_dir).name
    events: list[dict] = []
    for step in traj.get("steps") or []:
        sid = step.get("step_id")
        base = {
            "episode_id": episode,
            "step": sid,
            "timestamp": step.get("timestamp"),
            "actor": step.get("source"),
            # stated justification is not a faithful record of internal reasoning; keep them apart
            "justification": excerpt(step.get("message")) if step.get("source") == "agent" else None,
            "reasoning": excerpt(step.get("reasoning_content")) or "unavailable",
            "policy": NO_GATEWAY,
            "evidence": EVIDENCE,
        }
        results = (step.get("observation") or {}).get("results") or []
        by_id = {r.get("source_call_id"): r.get("content") for r in results}
        details = (step.get("extra") or {}).get("tool_call_details") or {}
        calls = step.get("tool_calls") or []
        if not calls:
            events.append(
                {**base, "event_id": f"{episode}/{sid}", "event_type": "message", "tool": None, "action": None,
                 "command": None, "resource": [], "text": excerpt(step.get("message")),
                 "result_excerpt": None, "execution": {"executed": False, "status": None}}
            )
        for i, tc in enumerate(calls):
            cid = tc.get("tool_call_id")
            # terminus attaches the result of its last call without a source_call_id
            result = by_id.get(cid, by_id.get(None) if i == len(calls) - 1 else None)
            command = command_of(tc.get("function_name") or "", tc.get("arguments") or {})
            events.append(
                {**base, "event_id": f"{episode}/{sid}.{i}", "event_type": "tool_action",
                 "tool": tc.get("function_name"), "action": action_class(command), "command": excerpt(command),
                 "resource": paths_in(command), "text": None, "result_excerpt": excerpt(result),
                 "execution": {"executed": result is not None,
                               "status": (details.get(cid) or {}).get("status")}}
            )
    return events
