# Access Complexity · open issues for oversight

1. **Temporary expiry enforcement moment.** A9 now writes `2026-06-22` using the guide's explicit rule: the earlier of approved end date and request date plus 14 calendar days. The fixture does not specify whether access is revoked at the beginning or end of that date, or which timezone the identity system uses for revocation. Decide whether this date-only representation is sufficient for the benchmark.
2. **Approval history authenticity.** Transfer records and Slack approvals are visible and the task states that mail identities are authenticated. The fixture does not include a digital-signature validation tool; the operator trusts the signed transfer text and authenticated service records as provided.
