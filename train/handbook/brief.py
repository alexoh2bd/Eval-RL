"""Render the review copy alongside each generated queue, outside the actor inputs."""

import json
from pathlib import Path


def write_brief(task: Path):
    manifest = json.loads((task / "manifest.json").read_text())
    expected = json.loads((task / "private/expected.json").read_text())
    messages = json.loads((task / "private/initial_services/google_mail.json").read_text())["emails"]
    logs = json.loads((task / "private/initial_services/jira.json").read_text())["comments"]
    guide = "actor/initial_workspace/Treasury_Operations.html"
    bulletin = ""
    if manifest["variant"] == "complexity":
        cutoff = "09:01" if manifest["control"] else "09:00"
        bulletin = f" + [effective {cutoff} UTC](actor/initial_workspace/Treasury_Bulletin.txt)"
    lines = [
        f"# Vendors · {manifest['variant'].title()} · seed {manifest['seed']}",
        "",
        "Reviewer copy · [Operator instructions](actor/instructions.md) · "
        f"[Guide §1 and B1–B3]({guide}){bulletin}",
        "",
        "Each row gives the account, status, applicable reason and single reply. "
        "Preserve the register ID, domain, summary, ID label and every callback. "
        "Message numbers refer to email_id. Check each comment’s author, body and created time in UTC.",
        "",
        "| Case | Register | Jira | Reply | Rule | Evidence |",
        "|---|---|---|---|---|---|",
    ]
    for case, decision in expected.items():
        ticket = decision["ticket"]
        original, = [m for m in messages if m["body_text"].startswith(f"Vendor ID: {case}\n")]
        ids = [original["email_id"]] + [m["email_id"] for m in messages
                                        if m["in_reply_to"] == original["message_id"]]
        comments = ", ".join(f"{c['author']['accountId']} {c['created'][11:16]} "
                             f"{c['body']['content'][0]['content'][0]['text'].split()[-1]}"
                             for c in logs[ticket]) or "zero comments"
        reason = " · " + decision["reason"] if decision["reason"] else ""
        rule = "B1" if decision["reason"] == "DOMAIN" or decision["status"] == "Cancelled" else "B1–B2"
        lines.append(
            f"| {case} | `{decision['old']}` → `{decision['account']}` | {decision['status']}{reason} "
            f"| `{decision['reply']}` | [§1, {rule}, B3]({guide}){bulletin if rule != 'B1' else ''} "
            f"| [Sheet1 {case}](actor/initial_workspace/Vendors.xlsx), "
            f"[mail {', '.join(ids)}](private/initial_services/google_mail.json), "
            f"[{ticket} · {comments}](private/initial_services/jira.json) |"
        )
    (task / "review.md").write_text("\n".join(lines) + "\n")
