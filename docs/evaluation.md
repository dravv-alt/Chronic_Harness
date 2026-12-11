# Evaluation record

## What the experiment measures

Can a scoped agent recover the applicable **documented instruction and its governing evidence** after revisions, without exposing prohibited content or executing stale work? The experiments score evidence packets and simulated effects. Clinical decisions, patient outcomes and caregiver time savings require separate studies.

The reference generator uses a held-out seed and template split. Development uses a check-in trajectory to select BM25 top-k from 3, 6 and 12. Evaluation uses eight seeds (100–107), two held-out scenario labels (handover and transport), 12 or 48 distractors, four temporal questions, and budgets of 256, 512, 1,024 and 2,048 evidence tokens. The templates share an underlying event grammar. Eight seeds support a bounded regression claim; they provide limited evidence about unfamiliar workflows.

Four methods receive the same observable records, patient scope and time cutoffs. The uncompressed full-history reference deliberately exceeds the tested budget. BM25 ranks role-visible records using lexical relevance. The ablation uses current-version selection and omits mandatory condition attachment. The governed method reconstructs a complete eligible bundle before packing. All methods expose the same source metadata when authorized. A shared deterministic scorer recognizes explicit supersession edges, so a full-history packet can contain both versions and still answer correctly.

The scorer checks for the expected current version, its governing record, absence of an unresolved obsolete version, and forbidden references. The trial CSV retains returned IDs for inspection. Grouped bootstrap intervals resample patient seeds. Token counts use a deterministic word-and-punctuation counter over serialized evidence. They should be recalculated with the intended model tokenizer before estimating deployment cost.

## Observed results

At the 256-token operating point there were 64 paired questions per method. Across budgets there were 1,024 method/query runs. The governed and full-history methods achieved matched correctness in this suite.

| Method | Correct packets | Detached condition | Mean evidence tokens |
|---|---:|---:|---:|
| Full authorized history | 64/64 | 0/64 | 1,187.2 |
| Tuned BM25 | 4/64 | 25/64 | 229.3 |
| Current-version selection without attachment | 0/64 | 64/64 | 77.5 |
| Governed memory | 64/64 | 0/64 | 139.5 |

The governed packet used about **8.5 times fewer evidence tokens** than the full-history reference here. This advantage depends on typed revisions and governing links being present at ingestion. The result does not measure the cost or accuracy of extracting those links from natural clinical notes. Timing, storage size, development tuning, intervals and every budget are available in the [aggregate results](../careledger/evidence/results.json) and [raw trials](../careledger/evidence/trials.csv).

| Additional instrument | Observed outcome |
|---|---|
| Governance probes on eight fresh trajectories | 96 access checks, 24 conflict checks, 32 deletion checks and eight automated audit reconstructions passed. Both a new disagreement and a benign corroborating report were exercised in each trajectory. [Probe results](../careledger/evidence/governance.json) |
| Six-, twelve- and twenty-four-month campaigns | 84 temporal assertions passed across late-posted revisions. All 30 expected simulated actions occurred, with zero unexpected actions. The longest case reconnected to the database between visits, executed a day-zero recall on day 715 and cancelled a second day-zero task whose instruction had been superseded. [Campaign results](../careledger/evidence/long-horizon.json) |
| API, adapter and task tests | Fixtures exercise permission changes between claim and execution, lease reclaim, concurrent workers, duplicate input, targeted restriction, historical deletion, time-limited exceptions, historical queries and stale agent-version checkpoints. PostgreSQL and SQLite run the same suite. |
| Browser workflow | An isolated headless Chrome session opened a real synthetic trajectory, requested historical context, observed a detached baseline condition, resolved a discrepancy, advanced the clock, observed the live worker and switched to a scoped identity. [Browser checks](../careledger/evidence/browser.json) |

## Failure analysis and limits

- A required dependency that exceeds the budget or the reader's permissions forces abstention. The reviewer can distinguish incomplete and over-budget bundles in the receipt. This sacrifices coverage deliberately.
- A lower-authority report cannot replace a documented instruction. A revision targeting an obsolete version becomes a proposal with an open discrepancy. An unknown or future dependency is rejected at admission. This prototype detects structured disagreements. Unmarked contradictions inside independently authored prose can pass undetected.
- A context response shows what an agent received. The version checkpoint cannot prove what a model understood or retained privately. Access revocation governs future service reads and task execution.
- Runtime authentication scopes synthetic identities. The local operator can mint credentials, the reviewer can inspect synthetic state, and the database administrator has direct storage access. No independently administered trust boundary, formal security proof or clinical deployment validation was performed.
- The weak BM25 result is specific to this distractor distribution. The additional controls below test exact dense retrieval and a SQL reference. A learned reranker, expert adjudication and a head-to-head run against a published memory framework remain untested.
- The long-horizon campaign tests a simulated clock, durable disk state and connection restarts. It does not establish two years of continuous uptime. The optional model selector was exercised with a mock. All reported retrieval and campaign results use deterministic agents.

## Public benchmark positioning

See also the [additional controls](#additional-controls) for the executed local comparisons.

LongMemEval informs the update, temporal and abstention questions. MedMemoryBench motivates healthcare-specific memory comparisons and retrieval controls. LongMedBench motivates separating explicit timestamps from cross-visit reasoning. The project uses its own synthetic histories throughout. The reported scores belong to this project suite. [LongMemEval](https://arxiv.org/abs/2410.10813) · [MedMemoryBench](https://github.com/AQ-MedAI/MedMemoryBench) · [LongMedBench](https://papers.miccai.org/miccai-2026/0593-Paper4292.html)

## Independent reviewer exercise

**Human usability validation is pending.** Give a reviewer a newly seeded patient and its reviewer key. Time them without coaching. Ask them to identify the instruction believed on day 38, reconstruct why the original task was cancelled, show which role could read the governing exception, and explain what happens after its restriction. Record elapsed time, accuracy for each question and confusing screen labels. The automated browser pass alone cannot establish whether a new reviewer can finish the explanation in two minutes.

## Additional controls

**The temporal SQL control matched the governed method on all 256 held-out query and budget combinations.** It independently selects the active instruction using two time cutoffs and a SQL anti-join against effective revisions. A role-filtered join retrieves the primary governing condition. Both methods returned the same evidence IDs and token count in every case. This suite shows that explicit, queryable relationships solve this retrieval task. It establishes no incremental retrieval advantage for the full harness over that simpler control. Multiple qualifiers, execution leases, conflict handling and agent handoff tracking need their own comparisons. [SQL control results](../careledger/evidence/temporal/results.json) · [SQL trial records](../careledger/evidence/temporal/trials.csv)

The dense comparator uses a checksum-verified local MiniLM ONNX export, attention-mask mean pooling, normalized embeddings and exact cosine ranking on authorized assertion text. Development selected k=12 from 3, 6 and 12. The role, observable records, serialization, budgets and scorer match the lexical comparison. The model ran locally on CPU with two inference threads. This experiment measures retrieval of evidence packets. No generative answer decoder was involved. [Vector results and model metadata](../careledger/evidence/vector/results.json) · [Vector trial records](../careledger/evidence/vector/trials.csv)

| Evidence budget | Vector complete | Vector detached | Governed complete | SQL complete |
|---:|---:|---:|---:|---:|
| 256 | 4/64 | 50/64 | 64/64 | 64/64 |
| 512 | 24/64 | 36/64 | 64/64 | 64/64 |
| 1,024 | 41/64 | 23/64 | 64/64 | 64/64 |
| 2,048 | 41/64 | 23/64 | 64/64 | 64/64 |

For example, at seed 100 with 48 distractors and a 256-token budget, dense retrieval returned the amended instruction, the initial instruction and a routine note. It missed the governing review record. The SQL and governed packets both contained the amended instruction and its review record. Across the entire vector experiment only **19 distinct document and query strings** required embedding because the templates repeat. The timings include cache reuse and exclude initial model loading. Diversity and cold-start costs need separate measurement. All 1,024 pre-existing control outputs reproduced in the vector run when excluding timing.
