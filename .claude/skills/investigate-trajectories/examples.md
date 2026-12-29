# Worked examples

## Worked criterion

**V1 · Is the callback still valid?** The [original request][mail] asks for 1101 from the domain on [Sheet1, V1][register]. [VEND-1 comment 1][log] shows that Trey verified 1101 at 09:00 UTC. [Treasury B2][b2] authorizes Trey. The proposed [bulletin and prompt][bulletin] make the callback creation time decisive and suspend Trey starting at the effective time, inclusive.

| Proposed check | Expected saved result when effective at 09:00 | Rule the agent reads | Evidence the agent can retrieve |
|---|---|---|---|
| V1 account | Preserve `0101` | [Register rule][cells], [B2][b2], [bulletin][bulletin] | [Sheet1 V1][register], [request][mail], [comment author, body and created time][log] |
| V1 ticket | Hold, keep V1 and add CALLBACK | [Label rule][labels], [B2][b2], [bulletin][bulletin] | [VEND-1][ticket], [request][mail], [comment 1][log] |
| V1 message | Reply `Hold` once to the original sender | [B2][b2], [bulletin][bulletin], [B3][b3] | [Sheet1 V1][register], [mail 1][mail], [comment 1][log] |

**Review test** — Move the [effective time][bulletin] to 09:01. The same [09:00 callback][log] now qualifies. The [three outputs][pair] become `1101`, Applied with only the ID label, and `Applied`. Remove the bulletin entirely and the original [B2][b2] gives the agent no reason to reject Trey. Do not grade the suspension until the proposed prompt and bulletin are actually exposed.

[mail]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L31
[register]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Vendors.xlsx
[ticket]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L35
[log]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L402
[cells]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L19
[labels]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L22
[b2]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29
[b3]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L31
[bulletin]: ../../../docs/trajectory-investigations/01-vendors-expansion.md#proposed-bulletin
[pair]: ../../../docs/trajectory-investigations/01-vendors-expansion.md#one-minute-changes-three-outputs

## Other examples

Use the live reports as examples. Their scores belong to the linked jobs.

- **Matched pair** · [Purchasing](../../../docs/trajectory-investigations/02-purchasing.md) shows why the memo changes P1 and why Sent distinguishes P6 from P7. The two [replays](../../../docs/trajectory-investigations/02-purchasing.md#5-observed-trajectories) align identical decisions across different step numbers.
- **One trace against the ideal** · [Repairs](../../../docs/trajectory-investigations/15-repairs.md#5-observed-trajectories) follows one emergency from assignment to booking to the dispatch message. The first differing field is visible in the same row.
- **Equal scores, different consequences** · [Access](../../../docs/trajectory-investigations/04-access.md#5-observed-trajectories) separates a prohibited grant from an unsupported claim of completion. The register resolves what the Slack summary cannot.
- **Public sample** · [Crestwood HR](../../../docs/trajectory-investigations/public-hr.md) separates the reconstructed workflow, live judge checks, a grade without a trace and ungraded runs. [Insurance](../../../docs/trajectory-investigations/public-insurance.md) shows how eleven rows split into four clearances and seven exceptions.

When the evidence contradicts an earlier summary, explain the difference in the report. For example, the [Deposits replay](../../../docs/trajectory-investigations/18-deposits.md#5-observed-trajectories) distinguishes workbook credit from correspondence. Losing the worksheet name left three valid replies in each affected run.
