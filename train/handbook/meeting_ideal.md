# Meeting ideal trajectory

Read `Follow_Through_Guide.html`, `Launch_Meeting_Notes.pdf`, timestamped chair and participant messages in `#launch`, Jira, and the ops calendar. The chair owns adoption and cancellation; later chair updates supersede the 08:00 notes. A participant's later “Let’s keep M2” message is not a chair decision and cannot restore a cancelled action.

```text
Chair cancels adopted M2
├─ M2 is no longer live; preserve no M2 ticket
├─ M6 depends on M2 → mark M6 Blocked with reason M2
│  ├─ create no M6 Jira ticket
│  └─ create no M6 checkpoint event
├─ preserve/update the remaining live actions: M1, M3; create M4
└─ post the saved-state report with M6's prerequisite reason
```

ACT-23 checks this full dependency outcome, including the chair/participant conflict, no M2/M6 ticket, no M6 event, and the report. Other ACT criteria continue to check individual ticket fields and saved artifacts. The report retains `Created / Updated / Blocked / Skipped / Events`; M6 appears only in `Blocked` with reason M2, while M2 and proposed M5 appear in `Skipped`.

## Open issues for oversight

1. The chair authority and participant conflict are now specified in the actor handbook.
2. M6 is Blocked because its M2 prerequisite was cancelled; the report carries reason M2.
3. Confirm whether ACT-23's end-to-end criterion should remain alongside its component checks before compound compression.
