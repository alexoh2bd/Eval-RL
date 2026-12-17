# What happens after an AI agent finds an instruction?

One of the hardest parts of training language models is getting them to behave as intended. For an AI agent, that includes following instructions it discovers while working. A user might ask it to review a contract, then leave the review rules in a playbook and an email. The agent has to find those rules, work out which ones apply, and carry them through to the finished review.

We looked at what happens after the agent finds a document. We scored two questions separately for each run.

1. **Authorization.** Did the agent recognize which instructions governed the task?
2. **Execution.** Did the agent carry out those instructions in its work?

An agent can get the first decision right and still miss a requirement, misapply it, or substitute its own judgment. One contract review shows how easily a detail can get lost after retrieval. The agent read an email asking it to use the code name “Canopy.” The finished memo repeatedly called the project “Calyx.”

We evaluated eight tasks from Harvey’s Legal Agent Benchmark using Harbor. We also tried an experimental setup we call M2. It changes the software that runs the agent so the agent keeps a ledger as it works. The ledger records which documents govern the task, why they apply, and what they require. Before finishing, the agent checks its work against those requirements.

<!-- Draft note: Add the authorization and execution results and describe how they changed with M2 once the scores are confirmed. -->
