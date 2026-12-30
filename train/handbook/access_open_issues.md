# Access task · open issues for oversight

1. **Approver transfer scope** — Current fixture changes West authority for every West request after the effective timestamp. Confirm if the transfer should apply to the whole team or only the named access class.
2. **Temporary access date arithmetic** — The fixture uses calendar days and an inclusive 14-day maximum from 8 June. Confirm whether the real policy should use calendar or business days and whether expiry date is inclusive.
3. **Existing access renewal** — The current A4 case is AlreadyActive and has no renewal. A separate explicit renewal case would test expiry updates, but increases scenario size.
4. **Withdrawal ordering** — A3 is treated withdrawn regardless of whether the withdrawal is after approval. The fixture should state and test exact timing precedence if that distinction matters.
5. **Control outputs** — The transfer changes A1 and A5 because both are West approvals after 09:00. If the desired matched pair should change exactly one request, change A5 to Central or give it an earlier timestamp.
6. **Atomic scoring** — Current grader checks status, grant, expiry and summary. It does not yet grade wrong owner or unrelated-field preservation as distinct atoms.
7. **Harness boundary** — This is a standalone JSON-state fixture with a reference operator and grader, not yet connected to the shared office-tool runtime. Confirm whether that is sufficient for this authoring phase.
