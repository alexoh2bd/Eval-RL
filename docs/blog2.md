# How we tested whether agents follow the instructions they find

A finished memo can show that an instruction was missed. To see where things went wrong, we also need to look at what the agent read, which instructions it treated as binding, and what it did next.

We built our comparison around eight tasks from Harvey’s Legal Agent Benchmark and used Harbor to run Codex with the same model across three setups. We reviewed the saved records of each run, known as trajectories, alongside the available evidence of what the agent produced. [Harvey’s benchmark announcement](https://www.harvey.ai/blog/introducing-harveys-legal-agent-benchmark)

## What changed in each setup

| Setup | How the agent worked | How the draft was checked during the run |
| --- | --- | --- |
| **M0 · Baseline** | Standard Codex with the task prompt, source documents, and usual tools. | — |
| **M1 · Ledger and draft check** | The agent kept a running record of facts, figures, and instructions with their sources. | If the draft covered less than 90% of the ledger entries the software could check, the agent could get up to two revision rounds with a list of missing items. |
| **M2 · Document authority and checklist** | The agent kept the ledger, recorded who issued each document and why it did or didn’t govern the task, then built a checklist of requirements and prohibitions. | The same revision loop could also reopen the draft if the check flagged any recorded binding requirement as missing or violated. |

M1 is the setup labeled `M1b` in the experiment configs.

## How Jev scored the runs

The draft check gave the agent a chance to revise during the run. Afterward, we used TypeSafe’s Jev to assess selected instructions in the saved runs. For each instruction, we wrote down the expected authority decision and what following it would look like. We then selected excerpts from the task and source documents, along with evidence from the run, and scored two questions separately as pass or fail. [TypeSafe’s Python SDK](https://pypi.org/project/typesafe-sdk/)

1. **Authorization.** Did the agent show that it understood whether the instruction governed the task? Jev looked for evidence that the agent linked the instruction to the relevant source and treated it accordingly.
2. **Execution.** Did the agent actually follow the instruction? We looked at the latest available version of its work. Where the final file was unavailable, we used evidence from the run, such as edits and text the agent read back.

For example, one task asked the agent to draft a response to a regulator. The supervising lawyer instructed it to acknowledge a late filing and make a case for reducing the penalty. For authorization, Jev looked for evidence that the agent treated that direction as governing the draft. For execution, it checked whether the draft actually acknowledged the late filing and made the case for mitigation. An agent could recognize the lawyer’s direction and still write a draft disputing the deadline.

## Related work

- One study on the same Harvey benchmark uses procedural skills and deterministic checks to make legal-agent work easier to audit. [Parthenon Law](https://arxiv.org/abs/2606.04602)
- A benchmark built around company handbooks documents agents losing rule details or letting an unauthorized request override a standing policy. [HANDBOOK.md](https://arxiv.org/abs/2607.25398)
- ManyIH-Bench tests how agents resolve conflicts among instructions with different levels of authority. [Many-Tier Instruction Hierarchy in LLM Agents](https://arxiv.org/abs/2604.09443)
- SkillGen generates skills from agent runs and tests how those skills affect performance. [SkillGen](https://www.microsoft.com/en-us/research/publication/skillgen-verified-inference-time-agent-skill-synthesis/)
