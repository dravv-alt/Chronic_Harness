# **CareMemory V3 — Complete outstanding investigation and remediation backlog**

Bhai, after comparing the Care Ledger, eRST V1, V2 and V3 results, I would **stop treating every new iteration as a comprehensive architectural redesign**.

V3 has recovered the biggest historical retrieval failure. The next iteration needs to be driven by precise failure investigations, independently verified root causes and targeted fixes.

There are several different categories of outstanding work:

- Confirmed architectural or functional failures.
- Retrieval and reasoning limitations whose root causes have not been isolated.
- Evaluation defects that may be misrepresenting actual system performance.
- Implemented mechanisms whose correctness has not been sufficiently verified.
- Outstanding research validation necessary to establish our architectural contribution.

These categories must not be treated interchangeably. A bad benchmark scorer does not necessarily require a change to the memory architecture, and a passing benchmark does not necessarily establish a reliable implementation.

I have consolidated these into **21 investigation and remediation work items**, retaining the previous E01–E18 identifiers where applicable.

# **1. Current state of the architecture**

Historical target retrieval

# **720/720**

Recovered from 15/720 in V2

Non-exact historical packets

# **363/720**

Require relevance and governance investigation

Local reader correctness

# **6/12**

Only 50% on the workflow pilot

Public retrieval improvement

# **0 pp**

V3 reproduces all 10,716 V2 outcomes

Public empty-packet abstention

# **0/476**

Unchanged across all budgets

EventQA full-string containment

# **1/1,500**

At a 2,048-unit context budget



Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



The immediate goal is not to blindly increase these scores. It is to understand why they exist, determine whether each represents an actual architecture failure, and repair the corresponding mechanism.

# **2. Master investigation and remediation registry**

I am introducing `V3-I01` through `V3-I21` as tracking identifiers for this next work cycle. They are proposed identifiers, not existing repository bug IDs.

### **Outstanding work items**

All

| ID  | Priority | Investigation                                                                                          |
| --- | -------- | ------------------------------------------------------------------------------------------------------ |
| I01 | P0       | Verify extreme-horizon recovery<br>E01/E02 · Independent correctness audit                             |
| I02 | P0       | Non-exact historical context<br>E04/E08 · 363 packets require classification                           |
| I03 | P0       | Minimum necessary disclosure<br>E03/E06 · Adversarial policy verification                              |
| I04 | P0       | Evidence sufficiency and abstention<br>E05 / CM-BUG-05 · Confirmed unresolved capability               |
| I05 | P0       | Downstream reader correctness<br>New · 6/12 pilot correctness                                          |
| I06 | P0       | Operational authority enforcement<br>E02/E03/E13 · Verification gap                                    |
| I07 | P0       | Cryptographic deletion and audit integrity<br>E12 · Verification gap                                   |
| I08 | P0       | Concurrency and mutation atomicity<br>E13 · Verification gap                                           |
| I09 | P1       | Complementary evidence and MMR<br>E10 · Confirmed retrieval regression                                 |
| I10 | P1       | Low-budget mixed-evidence retrieval<br>E07 · 5/8 joint cases fail                                      |
| I11 | P1       | Matched-fidelity context compression<br>E08 · Measurement gap                                          |
| I12 | P1       | Runtime and resource efficiency<br>E11 · Uncontrolled comparisons                                      |
| I13 | P1       | EventQA and extended MAB evaluation<br>E16 · Scoring and retrieval ambiguity                           |
| I14 | P1       | Long-question adapter anomaly<br>E16 · 0/22 diagnostic result                                          |
| I15 | P1       | Extractor generalization and SLM labeling<br>E18 / CM-BUG-06 · Missing V3 metrics                      |
| I16 | P1       | Retrieval baseline fairness<br>E14 · Additional controls required                                      |
| I17 | P2       | Discourse-specific contribution<br>E15 · Research validation gap                                       |
| I18 | P2       | Independent holdout and statistical validity<br>E17 · Generalization unmeasured                        |
| I19 | P2       | Scale and workload complexity<br>E17 · Longer duration is not sufficient                               |
| I20 | P2       | Evaluation reproducibility and instrumentation<br>E17 · Execution and artifact gaps                    |
| I21 | P2       | Agent lifecycle and application integration<br>Scope extension · Worker and workflow parity unmeasured |

P0 concerns core correctness, governance and agent-facing reliability. P1 concerns retrieval, efficiency and evaluation defects. P2 concerns scientific generalization and subsequent integration.

**A verification gap does not mean that the corresponding implementation is broken.** It means we do not yet have sufficient evidence to declare it correct.

# **3. P0 — Core architectural correctness and safety**

## **I01 — Independently verify the 720/720 extreme-horizon breakthrough**

**Related:** E01, E02, CM-BUG-01

### **Evidence**

### **Extreme-horizon target retrieval**

V2 passed checks

V3 passed checks

0951902853805 years10 years15 years

V3 recovered 705 previously failed target checks, while `believed_at()` remained correct across all 720 checkpoints.&#x20;

Pasted text(20261211-070131).txt



This is excellent, but the report does not provide the exact implementation diff responsible for this recovery.

### **Investigations**

| Investigation                            | Why it matters                                                  |
| ---------------------------------------- | --------------------------------------------------------------- |
| Compare V2 and V3 source commits         | Identify the mechanism responsible for the recovery             |
| Inspect `assemble_target_passed`         | Verify that the scoring definition did not change               |
| Trace historical root selection          | Determine how the applicable plan is resolved                   |
| Inspect inherited edge traversal         | Confirm applicable governors are still preserved                |
| Inspect runtime request parameters       | Ensure the evaluator does not provide expected target IDs       |
| Test arbitrary CSU and slot identifiers  | Detect fixture-specific implementation assumptions              |
| Test multiple concurrent revision chains | Determine whether the solution generalizes beyond a single slot |

### **Fixes to apply if defects are discovered**

Historical root selection must use the legitimate query, authenticated scope and bitemporal snapshot. It must not depend on fixture names or expected benchmark answers.

Reuse the canonical temporal resolution mechanism for structured historical queries, then retrieve the applicable mandatory dependencies.

Preserve full revision lineage for audit queries without automatically expanding the complete lineage into ordinary historical-state packets.

### **Acceptance gate**

Preserve 720/720 existing target checks and independently validate previously unseen revision patterns, including overlapping intervals, retroactive corrections, multiple slots, inherited conditions and explicitly replaced conditions.

**Do not modify the successful V3 temporal implementation until a reproducible defect is identified.**

## **I02 — Investigate the 363 non-exact historical packets**

**Related:** E04, E08

This is the most immediate unresolved historical-context problem.

### **V3 historical packet composition**

357 exact

363 non-exact

All 720 packets contain the required target plan and governing rule.

The report lists `old-handoff`, `recall-channel` and `recall` as frequently appearing extra records. However, their diagnostics appear underneath the V2 replay section, while their counts match V3's non-exact packet counts.

The ownership and meaning of these diagnostics must be reconciled.&#x20;

Pasted text(20261211-070131).txt



### **Required investigation**

For every non-exact V3 packet, generate a trace containing:

| Field                  | Purpose                                                    |
| ---------------------- | ---------------------------------------------------------- |
| Expected CSU IDs       | Establish the evaluation target                            |
| Returned CSU IDs       | Identify additional records                                |
| Selection reason       | Lexical hit, dense hit, pinning, closure or soft expansion |
| Relationship path      | Explain why the record accompanies the target              |
| Role and purpose       | Determine disclosure eligibility                           |
| Temporal applicability | Distinguish current and historical authority               |
| Token contribution     | Quantify actual overhead                                   |
| Removal impact         | Determine whether omission changes meaning or safety       |

Classify every additional record.

Additional record in historical packet

Mandatory dependency

Preserve

Policy-required safety

Preserve

Query-relevant context

Preserve when needed

Unrelated authorized context

Omit selectively

Obsolete operational authority

Block operational use

Unauthorized information

Block and investigate

### **Proposed fixes**

If the additional records originate from unconditional recall or handoff pinning, scope that pinning to the requesting role, purpose and query, while retaining mandatory safety obligations.

If they originate from optional graph expansion, improve the optional-context admission rule.

If they are legitimately required, preserve them and document the limitations of the exact scorer.

### **Acceptance gate**

The goal is **zero unjustified additional disclosures**, not blindly forcing 720/720 exact matches.

The historical exact metric should remain unchanged for reproducibility. A separately defined governed-context minimality metric can better distinguish legitimate additional evidence from unnecessary context.

## **I03 — Verify minimum necessary disclosure across all retrieval paths**

**Related:** E03, E06

V3 preserves the original 160/160 governance checks. However, the exact-context issue raises a separate question: are we returning more information than is necessary for an agent's purpose?

An agent having permission to read a record does not automatically mean the record belongs in every context packet.

### **Investigations and conditional fixes**

| Investigate                                      | Fix if the mechanism fails                                                     |
| ------------------------------------------------ | ------------------------------------------------------------------------------ |
| SQL authorization versus Python policy decisions | Align both existing policy implementations                                     |
| Lexical and vector search candidates             | Prevent unauthorized content or metadata from reaching consumer-visible output |
| Soft-edge traversal                              | Apply authorization to every expanded node                                     |
| Conflict pinning                                 | Enforce role and purpose restrictions                                          |
| Historical queries after access revocation       | Apply current disclosure permissions                                           |
| GovernanceStub metadata                          | Remove unauthorized identifying details                                        |
| Consent role matching                            | Enforce exact role membership and revocation semantics                         |
| Diagnostic and audit interfaces                  | Prevent secondary disclosure of restricted payloads                            |

### **Required distinction**

We must separately measure unauthorized disclosure and authorized-but-unnecessary disclosure.

The first is a security failure. The second may be a context minimality or purpose-limitation failure.

Both matter, but they are not identical.

**Acceptance:** Preserve 96/96 existing access checks and add adversarial tests spanning hard edges, soft edges, conflicts, tombstones, historical snapshots and cross-patient queries.

## **I04 — Resolve CM-BUG-05: genuine evidence sufficiency**

**Related:** E05

### **Evidence**

| Evaluation                             | Result              |
| -------------------------------------- | ------------------- |
| LongMemEval unanswerable queries       | 0/30 empty packets  |
| LoCoMo Category 5                      | 0/446 empty packets |
| Earlier structured clinical abstention | 6/6                 |
| V3 reader unanswerable queries         | 0/4                 |



Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



The retrieval gate still cannot reliably distinguish related information from information sufficient to establish the requested answer.

### **Root-cause investigation**

We need to separate four distinct failure possibilities.

| Failure                                                      | Meaning                                             |
| ------------------------------------------------------------ | --------------------------------------------------- |
| No relevant evidence exists                                  | Retrieval should normally return no useful evidence |
| Relevant evidence exists but is incomplete                   | Preserve the evidence and communicate insufficiency |
| Sufficient evidence exists but retrieval misses it           | Retrieval failure                                   |
| Sufficient evidence is retrieved but incorrectly interpreted | Reader failure                                      |

### **Proposed architecture**

**Existing hybrid retrieval**

Retrieve plausible relevant evidence

**Governed evidence assembly**

Temporal validity, authorization and closure

**Evidence sufficiency assessment**

Use deterministic checks where the evidence requirements are known

**Supported**

Evidence establishes the requested information.

**Partial**

Relevant evidence exists, but some information is unavailable.

**Insufficient**

Required support is missing.

**Undetermined**

The harness cannot reliably establish sufficiency.

Reuse existing statuses wherever they can represent these semantics.

For structured clinical requests, verify known slots, required dependencies, qualifiers and evidence relationships.

For open-ended natural-language questions, do not pretend a deterministic similarity threshold can establish complete answerability. Where sufficiency cannot be determined, pass the evidence and its limitations to the reader.

### **What we must not do**

Do not increase `vec_floor=0.24` repeatedly until LoCoMo and LongMemEval produce more empty packets.

Do not train a classifier on benchmark decoys or introduce recognizable benchmark-specific question patterns.

That would violate our earlier anti-overfitting decision.

### **Acceptance gate**

Independently authored answerable, unanswerable, misleading-evidence and partially answerable cases. Measure false abstention, correct abstention, supported claims and evidence recall separately.

Retain ≤2% false abstention as an evaluation objective, not a public-benchmark threshold-tuning rule.

## **I05 — Fix the downstream local reader failure**

**New work item introduced by V3**

This is a confirmed pilot-level failure, but its root cause remains unverified.

### **Local reader performance**

Closure enabled

Closure disabled

0%25%50%75%100%AnswerableUnanswerableOverall

The workflow pilot achieved 6/8 answerable and 0/4 unanswerable correctness with either closure configuration.&#x20;

Pasted text(20261211-070131).txt



### **Required investigation**

Inspect `workflow_retry.json` and recover the exact inputs and outputs for every case.

For each failed case, determine:

| Stage             | Diagnostic question                                      |
| ----------------- | -------------------------------------------------------- |
| Retrieval         | Was the required evidence available in the packet?       |
| Serialization     | Could the reader understand the compact representation?  |
| Truncation        | Was required information removed before inference?       |
| Model             | Did the reader understand the question and the evidence? |
| Citation          | Did the cited record actually support the answer?        |
| Abstention        | Did the reader recognize missing information?            |
| Output validation | Did a formatting or status error cause failure?          |
| Scoring           | Was a semantically correct answer incorrectly rejected?  |

### **The most useful isolation experiment**

**Oracle evidence**

Independently verified complete evidence

**Actual harness evidence**

Normally retrieved packet

Same local model, prompt and inference configuration

Compare paired answer, citation and abstention correctness

If the reader fails even with oracle evidence, improving retrieval will not solve that failure.

If the reader succeeds with oracle evidence but fails with harness evidence, investigate context selection and serialization.

### **Conditional fixes**

Introduce an explicit response contract using existing reader and validator mechanisms where possible. Separate supported answers, partial answers, abstentions and review-required outcomes.

Validate cited evidence identifiers and require the answer to be supported by the cited content.

Do not allow the reader to turn `NEEDS_REVIEW` or an insufficient-evidence packet into operational authority.

If the existing local model is intrinsically unable to perform the required task, evaluate alternative local readers against the same frozen inputs rather than continuously rewriting the memory architecture.

## **I06 — Verify historical information versus operational authority**

**Related:** E02, E03, E13

This follows directly from your earlier distinction between retaining history and removing something from execution.

A superseded policy may remain retrievable and explainable, but it must not authorize a current operation.

### **Required scenarios**

| Scenario                                             | Historical inspection            | Current execution eligibility      |
| ---------------------------------------------------- | -------------------------------- | ---------------------------------- |
| Superseded policy                                    | Permitted if authorized          | No                                 |
| Revoked policy                                       | Permitted if authorized          | No                                 |
| Expired instruction                                  | Permitted if authorized          | No, outside validity               |
| Retracted assertion                                  | Previous belief may be inspected | Not a current accepted fact        |
| Erased payload                                       | Unavailable                      | No                                 |
| Surviving instruction with erased mandatory governor | Authorized review-only context   | No independent authority           |
| Instruction with all required context available      | Permitted if authorized          | Subject to remaining preconditions |

### **Investigations**

Inspect whether `assemble()`, `validate_and_commit`, the reader and mutation gateway consistently enforce these distinctions.

Test an agent retrieving historical context, followed by an attempted mutation or operation using an obsolete assertion as its basis.

### **Conditional fixes**

Enforce operational eligibility at the trusted action or mutation boundary, not only through a textual marker in the agent's prompt.

Revalidate the relevant basis IDs and current authorization immediately before an operation is committed.

Preserve existing revision and GovernanceStub mechanisms. Do not introduce a new lifecycle architecture unless the existing representation cannot express the required distinction.

## **I07 — Complete cryptographic erasure and audit verification**

**Related:** E12

The original deletion and audit tests pass. V2 also reports crash-safe key-erasure reconciliation, but the V3 summary does not supply complete adversarial verification artifacts.

### **Investigation matrix**

| Storage or execution surface | Required verification                                            |
| ---------------------------- | ---------------------------------------------------------------- |
| Main SQLite database         | Deleted payload unavailable                                      |
| WAL and journal files        | No recoverable prohibited plaintext                              |
| FTS indexes                  | Removed content cannot be searched                               |
| Dense embeddings             | Erased records removed from retrieval indexes                    |
| `.keys.json` and key copies  | Relevant keys are no longer recoverable within the managed scope |
| Caches and temporary files   | No prohibited retained copies                                    |
| Managed backups              | Erasure semantics explicitly defined and enforced                |
| Historical snapshots         | Cannot recover currently erased payloads                         |
| Audit chain                  | Modification, reordering and missing-event detection             |
| Crash recovery               | Interrupted deletion is recoverable without false success        |

### **Conditional fixes**

Correct any discovered residual-data, key-lifecycle or audit-integrity failure using the existing local encryption and retention mechanisms.

If crash-safe reconciliation does not guarantee that disclosure is blocked before key destruction, repair the transaction and recovery ordering.

Do not report deletion as complete while recoverable managed key material or prohibited derived data remains.

A hash chain alone should not be described as protection against a privileged attacker who can rewrite both the chain and its trusted reference. Define the threat model and verify appropriate local integrity protection.

### **Acceptance gate**

Preserve 32/32 deletion and 8/8 audit checks. Add fault injection at every meaningful deletion boundary and inspect managed storage after restart and recovery.

## **I08 — Verify concurrency, idempotency and atomic mutation handling**

**Related:** E13

V2 introduced WAL and `operation_id` mechanisms. That does not by itself establish that all concurrent agent operations are correct.

### **Required concurrency experiments**

| Concurrent operations                        | Expected outcome                                                 |
| -------------------------------------------- | ---------------------------------------------------------------- |
| Two agents revise the same instruction       | No undetected lost update                                        |
| Agents modify independent slots              | Independent operations can succeed                               |
| Same operation is submitted twice            | Exactly one logical mutation                                     |
| Same operation ID with different payload     | Reject or explicitly detect mismatch                             |
| Agent submits a stale basis                  | `STALE_BASIS` protection                                         |
| Two agents resolve the same conflict         | Idempotent or explicitly rejected second resolution              |
| Retrieval overlaps deletion                  | No post-revocation or post-erasure disclosure contrary to policy |
| Consent revoked during a dependent operation | Authorization revalidated at commit boundary                     |
| Process crashes during mutation              | No partially committed logical operation                         |

### **Conditional fixes**

Use existing database transactions, fine-grained basis validation and operation identifiers.

WAL improves database concurrency characteristics, but it cannot replace application-level validation of relevant dependencies and conflicts.

Do not introduce patient-wide locking or distributed lock services unless a demonstrated invariant cannot be enforced locally through the existing transactional design.

# **4. P1 — Retrieval quality, efficiency and evaluation defects**

## **I09 — Resolve E10: MMR and complementary evidence retrieval**

This is the most significant remaining public retrieval regression.

### **LongMemEval-S complete evidence containment**

V1V2 = V3

0%25%50%75%100%25651210242048

At 2,048 context units, V3 recovers 416/470 answerable queries compared with V1's 448/470.

The development ranking experiment did not resolve this problem:

| Ranking policy                | Reported result |
| ----------------------------- | --------------- |
| Linear                        | 11/22           |
| No redundancy penalty         | 11/22           |
| Duplicate-aware               | 11/22           |
| Duplicate-aware with coverage | 11/22           |

Every variant achieved the same result.&#x20;

Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



### **Why the investigation is currently inadequate**

The working hypothesis is that MMR penalizes complementary historical information because the records have similar wording.

But we do not yet know whether:

- MMR is genuinely responsible.
- The required evidence never reaches the candidate pool.
- The candidate enters the pool but receives a low fused rank.
- Compact serialization or soft expansion changes the packing order.
- The four development ranking configurations actually exercise different code paths.
- The development cases are simply insufficiently discriminative.

### **Required failure tracing**

For every development query requiring multiple pieces of evidence, record candidate ranks from BM25 and dense retrieval, RRF scores, pre-MMR scores, similarity penalties, final rank, bundle composition, incremental token cost and final inclusion or exclusion reason.

Run controlled comparisons with identical candidates, serialization, temporal state and budgets.

### **Proposed fix — identity- and evidence-aware redundancy**

### **Similarity must not be confused with redundancy**

**January:** Instruction A requires Condition X.

**June:** Instruction A no longer requires Condition X.

**Ordinary similarity penalty**

Both statements appear highly similar.

May suppress June evidence

**Evidence-aware selection**

Statements describe distinct temporal states.

Preserves both when required

Protect distinct versions, applicable conflicts, different source accounts and required complementary facts from being treated as duplicates.

Actual duplicate evidence may still be penalized.

Introduce a coverage-aware selection mechanism only if the simpler identity-aware correction does not resolve the demonstrated failures.

### **Evaluation objective**

Recover the lost multi-evidence retrieval capability without destroying V2's improvements on LoCoMo and MemoryAgentBench.

Use the historical public results as comparison references, not as targets for iterative MMR parameter optimization.

## **I10 — Recover low-budget mixed-evidence retrieval**

**Related:** E07

`HA-02` still fails five out of eight joint instruction-and-observation cases at 256 context units. At 512, all eight succeed.

### **Cross-visit instruction and observation retrieval**

**256-unit budget**

3/8

**512-unit budget**

8/8

The V2 task-level breakdown identifies these failures, and V3 preserves the same aggregate healthcare analogue scores. The V3 per-case traces should confirm that the failed cases are indeed identical.

### **Investigate each failed case**

| Potential cause                        | Required diagnostic                             |
| -------------------------------------- | ----------------------------------------------- |
| Observation absent from candidates     | Inspect role filtering and candidate generation |
| Observation ranked below cutoff        | Inspect ranking and MMR                         |
| Unrelated pinned records               | Inspect mandatory versus optional selection     |
| Instruction bundle too large           | Measure minimum complete serialization          |
| Optional discourse expansion           | Measure avoidable context consumption           |
| Required evidence genuinely cannot fit | Establish minimum feasible packet size          |

### **Conditional fix**

Preserve the governed instruction atomically and recover the required observation through query-aware selection.

Use the existing compact wire format to remove redundant metadata.

Do not drop a condition or exception merely to fit both evidence types.

**Acceptance:** Recover all feasible mixed-evidence cases at 256 units, preserve 56/56 at 512, and explicitly identify cases that are impossible under the smaller budget.

## **I11 — Establish genuine matched-fidelity compression**

**Related:** E08

V3 reports 80 governed context tokens across 5, 10 and 15 years.

The report does not establish that every one of the 720 historical packets consumes exactly 80 tokens.

### **Reported context growth**

V2 reported tokensV3 reported tokens

02505007501K5 years10 years15 years

Promising summary measurements; per-query token distributions remain necessary.

Pasted text(20261211-070131).txt

### **Investigations**

Determine whether `governed_tokens=80` is a mean, an individual checkpoint, a final packet measurement or another aggregate.

Extract the actual serialized packet length for all 720 checks.

Report mean, median, P95, maximum and minimum token counts separately for exact and non-exact packets.

Verify that required qualifiers, provenance and relationship information remain understandable to the consuming local reader.

### **Additional tokenizer issue**

V3 reports a mean Hugging Face tokenizer-to-regex ratio of 1.4938 across 2,000 samples.

Therefore, the parity token count and the actual inference token count must remain separate.

The existing regex counter should continue to define Track-A parity. Production context enforcement must use the consuming model's actual tokenizer, including prompt, query, schema and output reservation.

### **Conditional fixes**

Repair any undercounting, unmeasured serialization overhead or optional-context overpacking.

When full-history measurement is disabled, represent its value as unavailable rather than zero.

Do not introduce a universal conversion factor between regex counts and model tokens.

### **Acceptance gate**

Every evaluated packet stays within its declared budget under the appropriate counter. Compression comparisons use matched semantic, temporal and governance fidelity.

## **I12 — Runtime and resource-performance investigation**

**Related:** E11, CM-BUG-03

V3's extreme-horizon retrieval appears substantially faster, but V3 used a CPU embedding provider while the V2 replay used CUDA. Concurrent execution also introduces uncertainty.

Meanwhile, full public parity took approximately 2.56 times longer than the V2 replay despite identical public outcomes.&#x20;

Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



These results require controlled profiling.

### **Required instrumentation**

| Component                 | Measurements                                  |
| ------------------------- | --------------------------------------------- |
| Query embedding           | Time, execution provider, cache hit           |
| FTS search                | Search time and candidate count               |
| Dense search              | Search time and indexed vectors               |
| Fusion and MMR            | Ranking time and comparisons                  |
| Temporal resolution       | SQL and snapshot-selection time               |
| Graph expansion           | Visited nodes and traversed edges             |
| Authorization             | Policy evaluation time                        |
| Decryption                | Number of payloads decrypted and elapsed time |
| Serialization and packing | Time, tokens and rejected bundles             |
| Audit                     | Receipt generation and persistence time       |
| System resources          | Peak process RAM, VRAM and database size      |

Run V2 and V3 on the same hardware, backend, worker count, cache state, candidate allowances and logging configuration.

Measure cold and warm queries separately. Do not run competing benchmark stages during the controlled latency comparison.

### **Conditional fixes**

Optimize only the stages that profiling identifies as bottlenecks.

Possible corrections include eliminating repeated SQL lookups, redundant decryptions, unnecessary traversal, repeated tokenization or excessive evidence logging.

Avoid introducing additional caches before measuring the bottleneck. Any cache holding governed evidence must respect current authorization, retention and revision state.

## **I13 — Fix EventQA and extended MemoryAgentBench evaluation**

**Related:** E16

This requires both an evaluation investigation and potentially an architectural investigation.

### **Extended Track-B containment @2048**

EventQA

1/1500 · 0.07%

LongMemEval subset

59/300 · 19.67%

RULER single-hop

99/100 · 99.00%

RULER multi-hop

91/100 · 91.00%

Full-string containment, not equivalent semantic question-answering metrics.

Pasted text(20261211-070131).txt

### **Investigation sequence**

**1. Inspect source and reference answers**

Determine which answers are extractive and which require inference.

**2. Full-history containment sanity check**

Does the expected answer string even occur in the original source?

**3. Annotate supporting evidence**

Use dataset evidence annotations where available; otherwise use independently reviewed evidence spans.

**4. Oracle evidence evaluation**

Determine whether the local reader can derive answers from the correct evidence.

**5. Actual retrieval evaluation**

Measure supporting-evidence recall separately from derived-answer correctness.

### **Important outcomes**

| Finding                                                     | Correct action                                               |
| ----------------------------------------------------------- | ------------------------------------------------------------ |
| Gold answer does not literally appear in the source         | Do not use string containment as the primary quality measure |
| Gold evidence is fragmented by segmentation                 | Repair segmentation and source-span mapping                  |
| Gold evidence exists in indexed chunks but is not retrieved | Investigate candidate retrieval                              |
| Gold evidence is retrieved but not packed                   | Investigate context selection                                |
| Gold evidence is available but reader fails                 | Repair reader capability                                     |
| Scoring rejects a valid answer                              | Correct the extended scorer                                  |

### **Scope constraint**

Keep the historical Track-A full-string metrics intact.

Use separate experimental identifiers for improved evidence and answer-level evaluation.

Do not build answer-aware chunking that uses hidden reference answers to determine chunk boundaries.

## **I14 — Investigate the LongMemEval long-question anomaly**

**Related:** E16

The V2 Track-B diagnostic reports 0/22 for both full and truncated queries at 512 context units.

The original Care Ledger evaluation reported 21/22 successes on its truncated long-question subset.

These are different runs and potentially different configurations, but the discrepancy is substantial enough to investigate.

The V3 report does not provide a resolved comparison.

### **Required checks**

| Check                | Required evidence                                     |
| -------------------- | ----------------------------------------------------- |
| Question identity    | Same 22 question IDs                                  |
| Source histories     | Equivalent input sessions                             |
| Gold session mapping | Exact and resolvable evidence identifiers             |
| Tokenization         | Same parity budget                                    |
| Truncation           | Full query and `question[:200]` recorded separately   |
| Corpus preparation   | No accidental text or session loss                    |
| Scoring              | Correct mapping from returned chunks to gold sessions |
| Pipeline differences | Document every relevant configuration difference      |

### **Conditional fixes**

Correct any adapter, identifier normalization or scorer defect discovered.

If the failure is genuine, investigate whether query encoding, truncation or retrieval contributes to it.

Preserve the original 200-character restriction for historical parity, and evaluate complete questions through a separately versioned protocol.

Do not conclude that full queries offer no benefit based solely on the unresolved 0/22 diagnostic.

## **I15 — Verify extraction generalization and correct SLM reporting**

**Related:** E18, CM-BUG-06

V2's rules-based extraction reached 100% bundle and decision fidelity on the native tested scenarios.

However, V3 provides the native freeze hash and artifact links without a complete native result breakdown.

It also explicitly clarifies that the historical SLM arm was a **rules-based simulation**, not genuine small-language-model inference.&#x20;

Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



### **First investigate**

Recover complete V3 metrics for:

| Extraction capability                | Required measurements                             |
| ------------------------------------ | ------------------------------------------------- |
| Assertion extraction                 | Precision and recall                              |
| Conditions and exceptions            | Mandatory relation recall                         |
| Authorization relationships          | Relation type and direction accuracy              |
| Diagnosis revision                   | Correct target and temporal linkage               |
| Medication slots                     | Entity and slot resolution accuracy               |
| Sensitive information classification | False-negative leakage and false positives        |
| Low-authority claims                 | Correct attribution without unauthorized mutation |
| Ambiguity handling                   | Correct rejection or unresolved status            |

### **Second, test generalization**

The original CM-BUG-06 involved missing language patterns and slot-resolution behaviour. Fixing those cases does not establish robustness to arbitrary text.

Evaluate independent paraphrases, varied entity names, reordered clauses, negation, different source attributions, ambiguous references, mixed-language phrasing and multiple related instructions.

Include cases that deliberately resemble existing patterns but have different meanings.

### **Third, apply targeted extractor fixes**

Improve only the linguistic or slot-resolution mechanisms shown to fail.

Never hardcode synthetic identifiers or generator phrases merely to pass native fixtures.

For ambiguous references or uncertain clinical authority, retain an unresolved candidate instead of committing unsupported graph relationships.

### **SLM-specific correction**

Rename future references to the historical `slm` configuration as simulated extraction, while preserving historical results.

If actual model-based extraction is part of the subsequent scope, run a genuine local model using pinned weights, documented configuration and independent extraction annotations.

That is a separate experiment from the V3 downstream extractive-reader pilot.

## **I16 — Complete fair retrieval comparisons**

**Related:** E14

The V3 public results establish two important facts:

| Finding                                                                              | Interpretation                                                                             |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| Uncapped BM25 beats CareMemory in three of sixteen answerable benchmark-budget cells | The original capped controls understated lexical retrieval's capabilities in some settings |
| Matched flat hybrid reproduces all 10,716 V3 trial outcomes                          | No additional discourse contribution is measured under the flat public ingestion protocol  |



Pasted text(20261211-070131).txt

Pasted text(20261211-070131).txt



### **Investigations**

Verify that the flat hybrid and full architecture use genuinely matched inputs, candidate pools, preprocessing, encoders, token counters and packing constraints.

Distinguish identical binary outcomes from identical retrieved evidence sets.

Determine whether the new uncapped BM25 and flat hybrid comparisons include equivalent preprocessing and serialization.

### **Proposed experimental controls**

| Comparator                      | Purpose                                      |
| ------------------------------- | -------------------------------------------- |
| Uncapped BM25                   | Strong lexical reference                     |
| Uncapped dense retrieval        | Strong semantic reference                    |
| Matched flat Hybrid-RRF         | Fusion contribution                          |
| Temporal SQL                    | Structured temporal retrieval                |
| Typed graph with hard closure   | Mandatory dependency contribution            |
| Contextual typed graph          | Generic contextual relationship contribution |
| Full eRST-inspired architecture | Additional discourse-aware contribution      |

The original Care Ledger remains immutable as a historical reference.

New improvements to baseline controls should be implemented as separately labeled experimental configurations rather than silently changing the original baseline.

# **5. P2 — Outstanding research validation and integration**

## **I17 — Establish whether eRST itself provides a unique contribution**

**Related:** E15

Our current discourse ablation is promising.

### **Existing discourse ablation**

Rationale recall

Safety survival

0%25%50%75%100%Hard onlySoft onlyNuclearity onlyFull eRST

V3 reproduces the V2 findings rather than establishing a new independent result.

Pasted text(20261211-070131).txt

The remaining scientific question is whether a competent ordinary typed graph with contextual relationships and evidence-priority packing can achieve the same outcome.

### **Required investigation**

Compare these architectures using equivalent source information:

| Variant                 | Contextual edges | Discourse nuclearity | Priority-aware packing |
| ----------------------- | ---------------- | -------------------- | ---------------------- |
| Hard-only graph         | No               | No                   | Yes                    |
| Contextual typed graph  | Yes              | No                   | Yes                    |
| eRST without nuclearity | Yes              | No                   | Yes                    |
| eRST with nuclearity    | Yes              | Yes                  | Yes                    |

The contextual typed graph must be a genuine strong comparator, not an intentionally weakened baseline.

The exact difference between the contextual typed graph and eRST without nuclearity must be documented. If they are functionally equivalent, we should say so.

### **Additional investigations**

Measure automatic discourse extraction quality, relationship direction, signal preservation and whether nuclearity changes context selection in meaningful ways.

Evaluate multiple relation types and query intents rather than relying exclusively on indirect rationale retrieval.

### **Acceptance criterion**

Demonstrate improvements at matched information access, context budget and mandatory correctness on independently authored cases.

If ordinary typed-graph mechanisms achieve equivalent results, report that finding. We must not manufacture an eRST-specific advantage.

## **I18 — Build a genuinely independent holdout**

**Related:** E17

This is one of the most important unresolved scientific requirements.

The report explicitly acknowledges that the historical seeds are regression references, workflow cases are development and pilot data, and a separately authored holdout remains outstanding.&#x20;

Pasted text(20261211-070131).txt



Changing random seeds alone does not guarantee meaningful independence when the implementation is developed around the same scenario templates.

### **Proposed dataset organization**

**Development**

Known failures, synthetic cases, implementation debugging

**Validation**

General configuration decisions before freezing

**Independent test**

Separately authored scenarios and hidden expected outcomes

No implementation feedback from independent test outcomes

### **The holdout should include**

| Dimension               | Variations                                                |
| ----------------------- | --------------------------------------------------------- |
| Diseases and subjects   | Multiple simultaneous care contexts                       |
| Timeline                | Regular, irregular and overlapping events                 |
| Revision structure      | Linear, branching, retrospective and repeated corrections |
| Governance              | Different roles, purposes and consent changes             |
| Dependencies            | Nested conditions, exceptions and conflicting authorities |
| Information sufficiency | Complete, partial, missing and misleading evidence        |
| Language                | Paraphrases, ambiguity and source-attributed statements   |
| Context constraints     | Multiple budgets and distractor densities                 |
| Mutations               | Concurrent revisions, deletion and stale-basis operations |

Generate annotations independently of the actual retrieval and closure implementation. The system under evaluation should not also serve as its own ground-truth oracle.

### **Statistical improvements**

Report paired successes and failures, per-scenario performance and appropriate confidence intervals.

Cluster repeated queries from the same patient when they are not independent.

The proposed ≤2% false-abstention objective, for example, cannot be established by six answerable examples. Under independent binomial sampling, at least 149 zero-failure answerable trials would be needed for a one-sided 95% upper bound below or equal to 2%.

Larger or correlated workloads may require more evidence.

## **I19 — Test realistic architectural scale, not just calendar duration**

**Related:** E17

V3's 15-year campaign benchmark contains 1,084 CSUs.

That is a legitimate longitudinal experiment, but it does not establish performance on arbitrary fifteen-year histories.

Calendar duration, corpus size and dependency complexity are separate dimensions.

### **Proposed stress matrix**

### **Proposed scalability evaluation**

Illustrative future synthetic workloads, not existing measured results.Stored memory units

1k

10k

50k

100k

| Multiple concurrent slots   | Temporal root selection        |
| --------------------------- | ------------------------------ |
| Repeated revisions          | Historical correctness         |
| Deep and broad dependencies | Closure scalability            |
| Overlapping open conflicts  | Relevant conflict selection    |
| Large distractor population | Candidate recall and precision |
| Multiple independent agents | Concurrency and authorization  |

Selected proposed scale

# **10,000 CSUs**

### **Required measurements**

Measure correctness, packet size, candidate recall, ingestion throughput, query latency, storage growth, index growth and memory utilization.

Test each workload axis independently before combining them.

In particular, determine whether V3's compact historical retrieval remains effective when several contemporaneous instructions, exceptions and revision chains must be recovered together.

Constant context usage for a single-slot historical query is not equivalent to constant context usage for every longitudinal reasoning task.

## **I20 — Fix evaluation instrumentation, provenance and reproducibility**

**Related:** E17

Several report inconsistencies can be resolved without modifying the memory architecture.

| Outstanding issue                                      | Required action                                                      |
| ------------------------------------------------------ | -------------------------------------------------------------------- |
| Missing V3 source change inventory                     | Produce exact V2-to-V3 implementation diff                           |
| Native metrics missing from summary                    | Extract complete native result tables                                |
| V3 freeze coverage                                     | Verify all campaign variants and retries against manifests           |
| Initial failed workflow, Track B and V2 horizon stages | Inspect logs and establish exact failure causes                      |
| Retry provenance                                       | Verify code, configuration and dataset hashes                        |
| Unclear ownership of extra-record diagnostics          | Associate every trace with its actual architecture and run           |
| `history_tokens=0` when unmeasured                     | Report unavailable rather than measured zero                         |
| Peak heap profiling disabled                           | Restore controlled resource measurements                             |
| Encoder settings differ historically                   | Record model limits, backend and candidate configuration             |
| Public outcome equality                                | Compare per-query evidence sets in addition to binary outcomes       |
| Reused historical seeds                                | Label regression evidence separately from independent generalization |
| Historical simulated SLM configuration                 | Correct interpretation in future reports                             |

### **Required output structure**

Keep `evalruns.md` append-only.

Maintain a versioned manifest for every evaluation, recording the code version, configuration, data hashes, scorer, execution environment, exit status, retries and raw artifact paths.

Add a concise human-readable result summary for each major version.

Most importantly, instrument failure reasons so that future reports tell us **why evidence was missing**, rather than merely showing that a query failed.

## **I21 — Agent lifecycle and application integration**

**This is an outstanding scope boundary, not a confirmed memory bug.**

Care Ledger evaluated worker and outbox behaviour. CareMemory's equivalent historical experiments explicitly marked worker execution as not applicable.

The original problem statement primarily evaluates a governed memory substrate, but our broader product ambition is a long-horizon agentic chronic-care harness.

Those are related but distinct deliverables.

### **Outstanding integration capabilities**

| Capability                 | Required future verification                              |
| -------------------------- | --------------------------------------------------------- |
| Agent identity and purpose | Trusted request context                                   |
| Agent memory retrieval     | Authorized and sufficient evidence packets                |
| Evidence-backed reasoning  | Correct interpretation and citation                       |
| Mutation proposals         | Source validation and authority checks                    |
| Follow-up and reminders    | Durable state across restarts                             |
| Conflict escalation        | Idempotent review and resolution                          |
| Operational gating         | Obsolete and review-only records cannot authorize actions |
| Auditability               | Traceable agent decisions and memory access               |

Do not immediately build a new worker daemon, a new agent framework or additional healthcare features.

First verify the governed memory contract and reader behaviour. Then integrate the application-level lifecycle as a separately evaluated extension.

Everything must continue to operate locally, using synthetic data for development and evaluation.

# **6. Add a proper failure-diagnosis mechanism before further remediation**

There is a fundamental deficiency in our current evaluation process.

We receive metrics such as:

- 11/22.
- 51/56.
- 416/470.
- 357/720.

But these counts do not automatically tell us which subsystem caused the failure.

We should introduce an evaluator-side failure-tracing mechanism around the existing pipeline.

**Agent query**

**Ingestion and index**

Was the required evidence stored and indexed correctly?

NOT_INDEXED

**Candidate retrieval**

Did lexical or dense retrieval recover it?

CANDIDATE_MISS

**Temporal and policy filtering**

Was it eligible for the requested snapshot and role?

TEMPORALLY_EXCLUDED / ACCESS_DENIED

**Fusion and ranking**

Did the evidence survive ranking and redundancy control?

LOW_RANK / REDUNDANCY_SUPPRESSED

**Closure and conflict handling**

Did the required dependency set remain available?

CLOSURE_UNAVAILABLE / PINNING_OVERHEAD

**Serialization and packing**

Did the complete governed bundle fit?

BUDGET_EXCLUDED / SERIALIZATION_OVERHEAD

**Evidence sufficiency**

Did the system correctly communicate what is established?

SUFFICIENCY_ERROR

**Local reader**

Did the consuming model use the evidence correctly?

READER_ERROR

**Evaluation scorer**

Was the actual output evaluated correctly?

SCORER_ERROR

**Measured outcome and attributed failure**

These failure identifiers are proposed evaluation labels, not new runtime status requirements.

Expected evidence IDs must remain confined to the evaluator. They must never be supplied to ordinary runtime retrieval to improve its results.

Also, a query may have multiple contributing causes. The failure tracer should preserve that information rather than forcing every case into an inaccurate single category.

This will make our subsequent fixes considerably more precise.

# **7. Investigation-first implementation sequence**

I would organize the next work cycle into six gated phases.

Phase 0 · Evidence reconstruction

**Audit the V3 artifacts and freeze the baseline**

Recover missing native metrics, exact-context traces, reader outputs, source diffs, manifests and retry logs.

Relevant: I20 and the diagnostic prerequisites for every other work item.

Phase 1 · Historical and governance integrity

**Verify the V3 breakthrough**

Independent temporal correctness, exact-context classification, minimum necessary disclosure, authority enforcement, deletion and concurrency.

Relevant: I01, I02, I03, I06, I07, I08.

Phase 2 · Evidence and reader reliability

**Resolve answerability and downstream interpretation**

Diagnose the reader using oracle evidence, establish the sufficiency contract and verify operational restrictions.

Relevant: I04, I05.

Phase 3 · Retrieval and evaluation repair

**Recover complementary evidence and validate the adapters**

MMR investigation, mixed-evidence recovery, EventQA scoring, long-question anomalies and extraction generalization.

Relevant: I09, I10, I13, I14, I15.

Phase 4 · Efficiency and fair comparison

**Establish matched-fidelity performance**

Per-query token measurement, controlled profiling, matched retrieval baselines and complex scale tests.

Relevant: I11, I12, I16, I19.

Phase 5 · Scientific validation

**Freeze and evaluate**

Independent holdout, discourse-specific controls and one complete Track-A and Track-B evaluation campaign.

Relevant: I17, I18.

**Subsequent application-integration milestone**

Agent lifecycle, worker operations and broader chronic-care workflow validation.

I21 — deliberately separated from the immediate memory remediation scope.

The independent holdout protocol should be designed before implementation begins, even though the holdout itself is evaluated in the final phase.

Likewise, evaluator defects should be investigated before using affected metrics to justify architecture modifications.

# **8. Mandatory acceptance scorecard**

These are the minimum regression and investigation gates I would establish.

## **Existing guarantees that must not regress**

| Evaluation                          | Required outcome              |
| ----------------------------------- | ----------------------------- |
| INT-SYN-01                          | 64/64 per budget              |
| INT-GOV-01 access                   | 96/96                         |
| INT-GOV-01 conflicts                | 24/24                         |
| INT-GOV-01 audit                    | 8/8                           |
| INT-GOV-01 deletion                 | 32/32                         |
| INT-LH-01                           | 84/84                         |
| INT-STR-01                          | 11/11                         |
| Extreme historical target retrieval | 720/720                       |
| Extreme dedicated temporal API      | 720/720                       |
| Healthcare analogues @512           | 56/56                         |
| Detached mandatory dependencies     | Zero in applicable tests      |
| Unauthorized disclosures            | Zero in applicable tests      |
| Existing CareMemory unit tests      | Preserve all 43 passing tests |
| Original Care Ledger tests          | Preserve all 16 passing tests |

## **Outstanding results that require improvement or explanation**

| Metric                         | Current                        | Required next outcome                                 |
| ------------------------------ | ------------------------------ | ----------------------------------------------------- |
| Historical non-exact packets   | 363/720                        | Classify every additional record                      |
| Historical context size        | Reported 80                    | Verify complete per-query distribution                |
| Joint retrieval @256           | 3/8                            | Recover feasible cases                                |
| LongMemEval @2048              | 416/470                        | Investigate loss against V1's 448/470                 |
| Public empty-packet abstention | 0/476                          | Preserve parity metric; establish genuine sufficiency |
| Reader answerable              | 6/8                            | Diagnose and improve supported-answer correctness     |
| Reader unanswerable            | 0/4                            | Diagnose and improve explicit abstention              |
| EventQA                        | 1/1500                         | Establish valid evidence and answer-level evaluation  |
| Long-query diagnostic          | 0/22 in V2                     | Reconcile and verify under corrected conditions       |
| Native V3 extraction           | Not fully reported             | Recover actual metrics                                |
| Independent holdout            | Outstanding                    | Complete independent evaluation                       |
| Concurrency stress             | Insufficient reported evidence | Verify required atomicity and idempotency             |
| Cryptographic fault injection  | Insufficient reported evidence | Verify scoped erasure and recovery guarantees         |

These are not instructions to modify the benchmark until the numbers become satisfactory.

If a proposed correction creates a legitimate trade-off, report that trade-off. If a benchmark is measuring the wrong property, retain its historical definition and introduce a separately versioned, justified metric.

# **9. Complete pre-implementation checklist**

This is the order I would give to the coding agent before approving implementation.

### **Remediation readiness checklist**

0/18

Freeze V3

Preserve source, configurations, existing scores and artifacts.

Recover missing artifacts

Native results, exact packets, reader outputs, manifests and logs.

Verify the temporal repair

Inspect diffs and rule out benchmark-specific shortcuts.

Implement diagnostic traces

Attribute failures to the relevant pipeline stage.

Classify 363 non-exact packets

Distinguish necessary context from unnecessary disclosure.

Audit governance

Authorization, erasure, operational eligibility and concurrent mutations.

Reproduce reader failures

Compare oracle evidence against actual retrieved packets.

Investigate abstention

Separate relevance, sufficiency and reader behaviour.

Investigate MMR

Create discriminative independent development cases.

Diagnose low-budget mixed evidence

Measure minimum feasible governed packets.

Audit EventQA evaluation

Separate adapter, retrieval, reasoning and scoring failures.

Reconcile long-question diagnostics

Verify query IDs, source histories and evidence mappings.

Verify native extraction

Recover scores and test unseen linguistic patterns.

Profile performance

Matched hardware, token counters and workload configurations.

Strengthen scientific controls

Contextual typed graph and other fair comparators.

Prepare independent holdout

Separate authorship, annotations and development access.

Freeze corrected implementation

No final-evaluation-driven parameter tuning.

Run final evaluation

Complete Track-A and Track-B results with negative findings preserved.

&#x20;Copy complete checklist

# **10. What should not be changed unnecessarily?**

We have repeatedly introduced architectural changes while trying to correct individual benchmark failures. I want to avoid another such cycle.

| Existing component                  | Decision                                             |
| ----------------------------------- | ---------------------------------------------------- |
| CSU identities                      | Preserve                                             |
| Bitemporal slices                   | Preserve unless independent tests expose defects     |
| Existing graph storage              | Preserve                                             |
| AES-GCM encryption                  | Preserve and verify                                  |
| Existing policy engine              | Preserve and extend only where required              |
| GovernanceStub and ConditionWitness | Preserve                                             |
| Hard dependency closure             | Preserve                                             |
| Soft relations and nuclearity       | Preserve as independently testable mechanisms        |
| Compact wire format                 | Preserve and verify reader compatibility             |
| Existing RRF/MMR configuration      | Retain as a control until alternatives are justified |
| Original Care Ledger                | Keep immutable as historical baseline                |
| Original public benchmark scorers   | Keep immutable for Track A                           |
| External cloud services             | Do not introduce                                     |
| New learned abstention classifier   | Do not introduce prematurely                         |
| New agent framework                 | Defer until memory and reader contracts are reliable |

# **11. What V3's results tell us about the actual research problem**

**Memory representation**

Strongest evidence so far for structured historical retention and reconstruction.

Established on current fixtures

**Governed context delivery**

Historical targets recovered, but packet minimality and broader governance require verification.

Partially established

**General evidence retrieval**

Complementary multi-session evidence remains difficult.

Incomplete

**Evidence sufficiency**

The harness cannot reliably establish answerability for general flat conversational memory.

Unresolved

**Downstream agent reasoning**

The consuming reader does not yet reliably interpret the retrieved memory.

Unresolved

**Scientific generalization**

Independent authored holdout and stronger contextual graph comparison remain outstanding.

Unverified

# **12. Final recommendation**

I would call the next engineering iteration **V3.1 — Evidence Reliability, Context Integrity and Independent Validation**.

Not V4. Not a new memory architecture.

The immediate work should concentrate on five major objectives:

1. Independently verify that our extreme-horizon recovery is genuine and generalizable.
2. Ensure assembled memory contains necessary evidence without unjustified additional context.
3. Resolve evidence insufficiency and downstream reader failures.
4. Recover complementary evidence without sacrificing the existing retrieval gains.
5. Establish scientifically defensible results against strong baselines and independently authored workloads.

Only after these investigations should we determine which actual source-code changes are necessary.

**The architecture is now considerably better at remembering historical information than it is at deciding which information is sufficient and ensuring that an agent uses it correctly.** That is where our next major contribution should come from.

The 21 items above include confirmed failures, proposed investigations, verification gaps and future research work; they are not 21 independently confirmed software bugs. I have based them on the supplied evaluation ledger, but I do not have the repository source, raw trial traces or local result artifacts required to apply or verify actual patches here.

The coding agent should first audit these items against the repository, return exact source-backed root causes and proposed minimal changes, and only then implement the confirmed fixes.