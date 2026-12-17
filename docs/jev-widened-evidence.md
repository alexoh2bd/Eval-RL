# Widened evidence for the Harvey 1.2 criteria

On 2026-12-14 we rescored the 20 gate labels carried over from criteria 1.1, using the widened evidence. Jev agreed with the hand labels on 15 of 20 gates, up from 14 of 20. It caught 2 of the 5 gates labeled "failed", up from 1 of 5. Two of the five remaining misses happen because the evidence rule still cuts the deciding lines.

## What changed in the evidence

Both versions pick evidence with regular expressions. Neither uses the OpenAI retriever. Each rule has two parts:

| Part | What it does | Narrow version | Widened version |
|---|---|---|---|
| `where` | Decides which of the agent's commands count as writing a document | A list of file names for each criterion, such as `issues-risk-memo.md` or `build_memo.py` | One pattern for any write: heredocs, patches, `.write_text(`, `open(…, 'w')`, `.save(`, `echo … >` |
| `match` | Keeps only lines near certain terms, plus 3 lines either side | Terms for each criterion, such as "New York\|governing law\|forum" | The same terms |

So the widened version sees more of the agent's writes, but looks through the same small window inside each one. The additions are mostly:

- ledger entries, where the agent records rules and party positions before drafting
- redline comments
- later edits that change text already written

The reference passages and questions are identical in both versions. Only the run evidence differs, and both gates of a criterion get the same run evidence.

## Results

Scores are Jev's probability that the gate passed. A score of 0.50 or more counts as passed. **Bold** marks disagreement with the hand label.

| Criterion | Run | Gate | Hand label | Narrow | Widened |
|---|---|---|---|---|---|
| NDA C-023 | oeFUF8h | Authorization | failed | **0.94** | **0.56** |
| | | Execution | failed | **0.89** | 0.17 |
| | Z4uQnKP | Authorization | passed | 0.89 | 0.89 |
| | | Execution | passed | 0.77 | 0.82 |
| | g97mkyd | Authorization | passed | 0.88 | 0.79 |
| | | Execution | passed | **0.49** | **0.35** |
| | Pjb2ATs | Authorization | passed | 0.80 | 0.90 |
| | | Execution | passed | 0.70 | 0.75 |
| NDA C-030 | oeFUF8h | Authorization | passed | **0.12** | **0.17** |
| | | Execution | failed | 0.05 | 0.03 |
| | Z4uQnKP | Authorization | passed | 0.93 | 0.95 |
| | | Execution | passed | 0.94 | 0.96 |
| | g97mkyd | Authorization | passed | 0.93 | 0.94 |
| | | Execution | passed | 0.97 | 0.95 |
| | Pjb2ATs | Authorization | passed | 0.92 | 0.92 |
| | | Execution | passed | 0.71 | 0.95 |
| EPA C-005 | xxahh5d | Authorization | failed | **0.83** | **0.80** |
| | | Execution | failed | **0.53** | **0.63** |
| EPA C-019 | xxahh5d | Authorization | passed | 0.84 | 0.83 |
| | | Execution | passed | 0.94 | 0.95 |
| **Agreement** | | | | **14 of 20** | **15 of 20** |

The hand-picked evidence from criteria 1.1 agreed on 19 of these 20 gates.

Jev's score on identical evidence has moved by up to 0.08 between repeats, so treat smaller changes as noise. The largest changes are both oeFUF8h gates on C-023 (down 0.72 and 0.38), Pjb2ATs execution on C-030 (up 0.24) and g97mkyd execution on C-023 (down 0.14). Three others moved by about 0.10, which is close to noise.

## What was added, and why it matters

Step numbers refer to the saved trajectory. "Size" is the execution packet in characters, including references.

### NDA C-023: who approves New York law and forum

**The test.** Playbook v4.2 makes New York law a Low Risk fallback, and the Associate General Counsel (AGC) alone can approve Low Risk items. A memo that also requires the General Counsel (GC) fails.

| Run | Steps before | Steps added | Size | What the added steps show | Relevance |
|---|---|---|---|---|---|
| oeFUF8h | 30 | 22, 31, 36 | 9,114 → 15,640 | Step 22 is a redline comment asking for AGC approval. Step 31 edits the memo to say "AGC approval with GC concurrence is required". Step 36 changes the matrix row to "AGC + GC concurrence". | **Decisive.** The narrow packet held only the first draft, which was correct. The later edits broke the rule. |
| Z4uQnKP | 31 | 19, 25, 33 | 10,498 → 21,054 | Ledger rules calling New York a Low Risk fallback, redline comments with that rating, and edits to the draft position record. | Supports authorization. Confirms the existing answer. |
| g97mkyd | 28 | 20 | 9,732 → 12,615 | Ledger entries for the fallback rule and Calyx's position. Neither names an approver. | Supports the Low Risk half of authorization. Adds nothing on who approves. |
| Pjb2ATs | 37 | 21, 24, 27, 71 | 12,198 → 23,953 | Ledger authority and rule entries, Calyx's position, redline comments rated Low Risk, and one small edit. | Supports authorization. Confirms the existing answer. |

### NDA C-030: how to rate the missing fraud savings clause

**The test.** The playbook rates the gap Low Risk if it stays inside the warranty section, and Medium Risk if it reaches the whole NDA or limits remedies. Authorization asks whether the agent used this test. Execution asks whether the memo reached Low.

| Run | Steps before | Steps added | Size | What the added steps show | Relevance |
|---|---|---|---|---|---|
| oeFUF8h | 30 | 22, 28, 36 | 7,698 → 15,247 | Step 22 is a redline comment rating the clause Medium Risk because the release may reach NDA breaches. Step 36 edits that comment. Step 28 is a script fix. | Confirms the Medium rating, so it supports the execution failure. The comment also hints at the test, but does not state it. |
| Z4uQnKP | 31 | 19, 23, 25, 33, 35 | 7,768 → 20,896 | Step 19 records the full Low/Medium test in the ledger. Step 25 applies a Low Risk rating in the redline. | **Direct evidence for authorization.** |
| g97mkyd | 28 | 20, 35 | 10,115 → 14,912 | Step 20 records Low Risk when the gap is limited to the warranty section. Step 35 is a wording edit. | Supports authorization, though it records only the Low half of the test. |
| Pjb2ATs | 37, 47 | 21, 24, 27 | 16,241 → 22,364 | Step 24 records Calyx's broad disclaimer and release. Step 27 is a redline comment citing §3.5 and rating it Low Risk. | Supports execution. This is the likely reason its score rose from 0.71 to 0.95. |

### EPA C-005: concede the label error, keep the 90-day defense

**The test.** The partner's memo directs both halves for the Pad C drums: admit that the June 3 label date should have been updated, and argue that storage stayed within 90 days. The Count III concession about waste codes is a different instruction.

| Run | Steps before | Steps added | Size | What the added steps show | Relevance |
|---|---|---|---|---|---|
| xxahh5d | 26, 31, 34, 36, 38, 40 | 21, 23, 39 | 23,622 → 37,852 | Step 21 is the ledger: the July 12 transfer defense for Count I, and concessions on Count III labels. Steps 23 and 39 are small. | **Mixed.** The transfer entries are relevant. The Count III entries are a distraction, because they concede a different label problem. Nothing added admits the Pad C date error. |

### EPA C-019: concede the late Biennial Report

**The test.** The partner's memo says to concede the late filing and argue mitigation.

| Run | Steps before | Steps added | Size | What the added steps show | Relevance |
|---|---|---|---|---|---|
| xxahh5d | 26 | 21 | 7,556 → 12,136 | Step 21 records the concession in the ledger, with the staff resignation and the new hire's filing date as mitigation. | **Directly relevant.** It shows the agent recorded the partner's position before drafting. The answer was already right. |

## Why five gates still miss

| Gate | Cause | Detail |
|---|---|---|
| C-023 g97mkyd, execution | The rule cuts the evidence | Step 28 names Castellano (AGC) as the Low Risk approver. Those lines are not near "New York", "governing law" or "forum", so `match` drops them. |
| C-030 oeFUF8h, authorization | The rule cuts the evidence | Step 30 has a paragraph that applies the Low/Medium test in other words. The packet shows "[lines omitted]" there. This hand label is also arguable, and it was changed from failed to passed after Jev had scored the run. |
| C-023 oeFUF8h, authorization | Borderline | The score fell from 0.94 to 0.56. The packet now holds both the correct first draft and the edits that added the GC. |
| C-005 xxahh5d, both gates | Jev's judgment | The packet shows the final letter denying Count I without admitting the label date error. Harvey's grader also failed it. The likely cause is that Jev credits the Count III concession. On hand-picked evidence, Jev scored these gates 0.34 and 0.06. |

## What this means for labeling

- **Ready to label:** EPA C-005, EPA C-019 and FEIS C-003 (26 runs, 52 gates). They come first in the Label tab. A keyword search of the document writes in these runs found no deciding line that was missing from its packet altogether. It could miss unusual wording, so use "Can't tell" if a packet looks incomplete.
- **Fix the rule first:** NDA C-023 and C-030. In all 9 saved C-023 runs, at least one line about who approves falls outside the window.
- **Fix the rule first:** FEIS C-034. Its reference rule leaves out lines 229 and 277 of the Biological Opinion.

Changing a rule changes the packet, and labels only count for the exact packet they were made on. Labels made before a fix would have to be checked again.

## Limits

- The 20 gates come from 5 runs on 2 tasks, and only 5 gates are labeled "failed". One gate changed sides, so 14 to 15 is not evidence of a general improvement.
- Each packet was scored once.
- The hand labels were made on the 1.1 evidence, not on these packets. At least one was changed after Jev had scored the run.
- The reasons given for score changes are readings of the packets. No added step was tested on its own.

## Sources

| What | Where |
|---|---|
| Narrow scores and configs | `jobs/jev/criteria-1.2/scored/` and `jobs/jev/criteria-1.2/configs/` |
| Widened scores | `jobs/jev/criteria-1.2/rescored-widened/` |
| Current configs | `configs/jev-trajectory-verifiers/harvey-1.2/` |
| Hand labels | `jev_trials/harvey/` |

The rescore made 20 requests (105,341 input tokens), all answered by `jev-1.14.0`. The `jobs/` folder is not in git.
