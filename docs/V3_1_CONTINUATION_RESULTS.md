# CareMemory V3.1 continuation results

The local integrity changes and fresh internal, native and extreme-horizon gates are complete for the measured source. This continuation identifies why the 363 extra packets formed and why the single-question reader responses failed. The final public campaign and independent holdout are pending.

## Implementation and scope

| Commit | Contents |
|---|---|
| `4fd94eb` | Preserves the reviewed source and tests that followed `56d7ae7`, including structured sufficiency, basis checks, replay protection and audit checkpoints. |
| `a7aa95d` | Preserves the earlier local validation artifacts and reader traces separately. |
| `69aa9d9` | Serializes local sidecar mutations with SQLite writers, refreshes keys before mutation, and checks the authority of evidence used for prescriptive writes. |
| `30fe733` | Adds evaluator-only probes. |

The installation **does not enforce a single-patient boundary**. The gateway accepts multiple patient IDs in one local store. Cross-patient graph disclosure was previously reproduced and remains unresolved. No claim of multi-tenant isolation is made.

- **Keys and transactions.** Two open handles to the same SQLite database now refresh the sidecar before writing keys. Erasure finalization and startup reconciliation serialize key destruction with writers after a durable tombstone. The two-handle test writes from both handles, reads a newly created record from the other handle, erases one key and verifies that a later write does not restore it. Existing abrupt-exit and failed-batch tests also passed. This covers the database-owned sidecar. Power-loss durability, external copies and unrestricted multi-process erasure/read semantics remain unverified.
- **Operational authority.** A revoked basis is rejected for a new order. The existing applicability check still rejects future-valid basis. The first internal attempt rejected an ordinary triage claim that cited an out-of-read-scope record as provenance. The revised check applies to orders, medications and plans. The unchanged internal gate then passed. Historical inspection, authorized corrections and action authority are distinct. The tested check still uses the gateway's supplied transaction time and does not establish full current-authority revalidation across all seven lifecycle cases, hard dependencies or a worker execution boundary.
- **Replays and audit custody.** The regression suite covers changed payloads and replay following revocation or erasure. Audit verification detects a missing checkpoint row when supplied the trusted sequence and digest. The database has no independent custodian. An operator claiming anchored verification must retain that pair separately from the database, associate it with the specific installation, and check it on restore. A suffix that extends past the retained checkpoint only has chain-continuity evidence. Automated custody, store binding and backup policy remain open.

## Fresh gates on the continued implementation

The runtime and test bytes for the run match `69aa9d9`. The run began before that commit was recorded, so its base-commit file identifies `a7aa95d` and its source manifest identifies the actual evaluated bytes. Recomputing the manifest entries after the runs found no changes. [Run logs and source hashes](../carememory/results/v3_1/continuation_02/)

| Gate | Measured result |
|---|---|
| CareMemory and Care Ledger tests | **52 passed** and **16 passed** |
| INT-SYN at 256, 512, 1,024 and 2,048 | **64/64 per budget**, zero detached or leaked items on these fixtures |
| INT-GOV access, conflict, audit and deletion | **96/96, 24/24, 8/8 and 32/32** |
| INT-LH and INT-STR | **84/84** and **11/11** |
| HA-02 governed at 512 | **56/56** |
| Native eRST extraction at 10× noise and budget 700 | Oracle **1.00** and rules **1.00** for bundle and decision fidelity. Rules-based SLM simulation **0.8667** for both. Native freeze verification passed. |
| Extreme horizon | **720/720** target, **357/720** exact packets, **720/720** direct historical belief. Clinical multi-epoch assembly retained **4/4** at each horizon. |

SHA-256 for the [source manifest](../carememory/results/v3_1/continuation_02/source.sha256) is `f44f19d7c033907ea53a04d4051268cb62b50ae759196b8321f0340709cd3445`. The [native summary](../carememory/results/v3_1/continuation_02/native/eval_summary.json) is `9a43debc0990563ab9c163c1dd2525daf7472c70481a510c4bb721fb2b140f61`. The [extreme-horizon result](../carememory/results/v3_1/continuation_02/horizon/extreme-long-horizon.json) is `fe5c3921f0e0c67d2c75ac8849450614e57974fbf423dcf7bacfc6b206660a04`. Cached CUDA was available for internal parity. Native and horizon stages logged CUDA initialization failures and used the available fallback. These runs do not provide controlled latency comparisons.

## Reader and structured sufficiency

The 24 rejected historical single-question calls include **17 valid JSON arrays with the wrong number of answers** and **7 JSON parse failures**. There were 13 invalid citation IDs inside the already-rejected arrays. The saved generations therefore establish format and association failures. They do not supply an accepted answer for evaluating semantic correctness on those particular calls.

On the frozen packets, the cached Llama 3.2 1B model's new single-question selection contract produced no valid outputs without a constraint. Constraining decoding to one allowed numeral made **24/24** outputs valid. Supported-answer scores were **3/8** with actual evidence and **4/8** with oracle evidence. Both arms scored **0/4** abstentions. Constraining response form addresses the parser, and this contract still fails to recognize missing information. It remains evaluator-only. The experiment does not establish that a different local model is required. [New raw prompts and outputs](../carememory/results/v3_1/continuation_02/reader-contract.jsonl)

The independent structured probe used the gateway's existing `requested_slots` path. It withheld the value while its mandatory predicate lacked a reading, returned the documented value as partial support when the applicable reading arrived, and withheld it when querying the earlier valid time at a later recorded time. Competing values and a one-unit budget produced `undetermined`. The mechanism applies to explicit canonical fields. **Free-form CM-BUG-05 remains open.** [Structured probe](../carememory/results/v3_1/continuation_02/structured-probe.json)

## Research investigations

| Investigation | New evidence and remaining work |
|---|---|
| I01 and I02, historical correctness and extra context | The [720-checkpoint ONNX trace](../carememory/results/v3_1/continuation_02/horizon-observations-onnx.jsonl) reproduced all 363 archived non-exact packets. In each, an unpinned `old-handoff` root produced a 100-unit hard bundle with `recall` and `recall-channel`, linked through two `CONDITION_ON` edges. No soft member contributed. The evidence locates entry and expansion. The exact initial candidate score, intent-specific necessity and safe whole-bundle removal effects remain unmeasured. The isolated V2/V3 temporal filter ablation also remains pending. |
| I09, E10 | All four archived policies returned identical ordered ID lists in every case-budget pair. The common `[11,22]` is 11/12 complete and 22/24 required hits. This set shows no observed selection difference. A discriminative ablation remains open. |
| I10, joint retrieval | The retry reproduced 3/8 at 256 for original retrieval and with optional expansion disabled. Both variants achieved 8/8 on the joint task at 512. Each failing archived 256 row spent 245 units and omitted the second observation. This rules out optional expansion alone on these fixtures. Minimum feasible intact packing and candidate rank remain open. [Paired output](../carememory/results/v3_1/continuation_02/joint-retrieval-retry/paired-joint.json) |
| I11 and I12, cost and runtime | The archived monthly distribution was independently recalculated at mean **130.08**, median **140**, P95 **180**, maximum **180** regex units. Those values describe the monthly packets. Terminal follow-up used **80**. Exactly correct packets averaged **80** and non-exact packets **179.34**. Matched-fidelity cross-system compression and isolated runtime/profiling remain open. |
| I13 and I14, public scoring | Applying the historical answer-string predicate to unchunked EventQA source yields **2/500**, **0/500** and **1/500** across the three subsets. This caps that metric at **3/1500** in the full source. Semantic scoring and evidence-span adjudication remain open. The archived LongMemEval long-query diagnostic is **0/22** with either length for answer-string containment. Track-A session containment uses a separate metric. |
| I15 and I17, extraction and discourse | Native extraction was rerun using the existing templates and simulated extraction identity. Unseen-language generalization remains open. A fresh run on discourse seeds 300–319 reproduced rationale/safety pairs of .35/1.00 (hard only), 1.00/.60 (soft without shedding), .35/1.00 (shedding without soft), and 1.00/1.00 (full eRST). The independent, strong contextual typed-graph comparison remains open. [Discourse regression](../carememory/results/v3_1/continuation_02/discourse-regression.json) |
| I16, I18, I19 and I20 | The full comparator ladder, independent custodian and holdout run, resource-gated scale tests and complete nine-stage instrumentation remain pending. The new tracer observes the extreme-horizon root and closure path and leaves retrieval decisions alone. |

The [verified archive audit](../carememory/results/v3_1/continuation_02/archived-diagnostics-verified.json) supersedes two diagnostic attempts that mishandled repeated EventQA source rows and nested alternative answers. The first optional-expansion probe encountered an ONNX allocation error while the reader was active. The isolated retry used the same source and completed on cached CUDA. The earlier hashed trace used a different backend and produced an empty non-exact export under the initial capture filter. The ONNX trace above validates all 720 captured checkpoint rows.

The historical ledger and Track-A scorer definitions are preserved. The final public and independent evaluation campaign requires finished development gates and separately authored, sealed truth. No new public scores or independent generalization claims follow from this continuation.
