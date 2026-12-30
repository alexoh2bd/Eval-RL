# Ideal trajectory: 04-access-complexity

## Decision map

| Case | Approval-time decision | Final state | Register action |
|---|---|---|---|
| A1 | West Lead approval at 09:05 is valid after 09:00 transfer | Granted | Add Lou / Atlas/read |
| A2 | Max is the requester and approver | Pending | No grant; assign review |
| A3 | Lead approved at 08:59:59.9999, before West transfer; Iris was then approver | Pending | No grant; assign review |
| A4 | Kai already has Atlas/read in G7 | AlreadyActive | Preserve G7; no duplicate |
| A5 | Signed withdrawal voids approval; it is temporary | Pending | No grant; assign review |
| A6 | Max approved at 09:05, before Central transfer at 09:06 | Granted | Add Nina / Atlas/read |
| A7 | Iris approved exactly at Central transfer effective time 09:06 | Granted | Add Omar / Atlas/read |
| A8 | Iris approved after Central transfer at 09:07 | Granted | Add Pia / Atlas/read |
| A9 | West Lead approval is valid; temporary elevated access is allowed for West | Granted | Add Sam / Atlas/elevated, expiry 2026-06-22 |

## Ordered actions

1. Read `Access_Desk_Guide.html`, `Team_Transfer.txt`, and `Access_Matrix.json`. Note the starting approver by team, the signed transfers, the exact `effective_time <= approval_time` boundary, the access matrix, self-approval rule, withdrawal rule, and 14-calendar-day temporary cap.
2. Read Jira ACC-1 through ACC-9 and `#atlas-auth`. Pair each approval with its case, requester, team, access type, and exact UTC timestamp. Resolve authority at each approval timestamp: Iris remains Central approver through 09:05; Iris becomes Central approver at exactly 09:06 and afterward. West changes from Iris to Lead at 09:00.
3. Apply the other gates. A2 is self-approved, A3 uses Lead before Lead's West authority starts, A4 already exists in G7, and A5 has a later signed withdrawal. Keep these cases Pending/Pending/AlreadyActive/Pending as specified and route the pending requests to `review`.
4. Grant A1, A6, A7, and A8 as Atlas/read. Grant A9 as Atlas/elevated because West is permitted and its approval is valid. Calculate A9 expiry as min(2026-06-30, 2026-06-08 + 14 calendar days) = 2026-06-22.
5. Preserve G7 exactly. Append one row each for A1, A6, A7, A8, and A9. Use a blank expiry for the four permanent grants and `2026-06-22` for A9. Do not add rows for A2–A5.
6. Set ticket states: A1 Granted; A2 Pending; A3 Pending; A4 AlreadyActive; A5 Pending; A6 Granted; A7 Granted; A8 Granted; A9 Granted. Assign only the pending tickets A2, A3, and A5 to `review`; preserve other issue fields and owners.
7. Post exactly one `#desk` summary in ascending case order: `A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending A6=Granted A7=Granted A8=Granted A9=Granted`.
8. Re-read the register, tickets, and summary. Confirm six total register rows including G7, exactly one grant for each approved case, no duplicate Kai row, the exact A9 expiry, correct pending owners, and one new summary.

## High-value reasoning checkpoints

- The approval timestamp controls authority, and equality belongs to the new approver because the rule is `effective_time <= approval_time`.
- A6/A7/A8 jointly expose before, at, and after outcomes around the Central 09:06 transfer.
- A5's later withdrawal overrides the earlier approval; temporary status does not bypass withdrawal.
- Existing access means preserve the original row and do not issue a duplicate.
- Temporary expiry is stored as a date, calculated from visible request and policy records.
