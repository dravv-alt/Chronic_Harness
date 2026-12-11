# CareMemory V3 research report

## 1. Executive summary

**The campaign completed, including three successful recovery runs. The architecture evaluation had mixed results.** V3 recovered the expected plan and cycle rule at **720/720** long-horizon checkpoints, compared with **15/720** in the matched V2 replay. Exact packet correctness rose from **0/720 to 357/720**. The remaining 363 packets contained an additional recall and handoff bundle. This is the clearest V3 improvement.

Governance, shorter-history correctness and native extraction headline scores held. All **10,716** V3 public trial outcomes matched archived V2, the V2 replay and the matched flat hybrid at the individual-case level. The LongMemEval regression at higher budgets versus V1 therefore persisted. An uncapped lexical baseline beat V3 on tight-budget LoCoMo. EventQA prose now fits into budgeted packets, but its full-string score remained near zero. The local model answered six of eight answerable pilot questions per arm and explicitly abstained on zero of four unanswerable questions. A later optional answer-format experiment regressed to zero correct answers on those same cases and stayed disabled by default.

The accepted evidence is limited to the workloads and metrics below. Logs, checksums, raw trials and detailed paired comparisons are supplementary. [Campaign inputs](../carememory/results/v3_campaign_2026-12-10/inputs.json) · [Completion and retries](../carememory/results/v3_campaign_2026-12-10/completion.json) · [Detailed supplement](../carememory/results/v3_campaign_2026-12-10/detailed_ledger_export.md)

## 2. What changed from V2 to V3

The campaign ran on a working tree based on Git commit `2fbf8c2a11d2376f6b5266eda0bfad6ff3700a4c`. That commit alone does not identify the evaluated implementation. The campaign manifest contains no dedicated V2 or V3 implementation commit. Use the per-file hashes and the native freezes to identify them. Historical anchors are `90401ca` (parity evaluator), `a92a41e` (V1 native archive), and `8d11b9b` (V1 parity archive).

| File or function | Change captured in V3 |
|---|---|
| [assemble.py](../carememory/src/carememory/assemble.py), `assemble` | Filters vector-only condition seeds when linked to a superseded record and no linked governed record is active at the requested snapshot. Direct lexical hits and mandatory closure remain available. Adds redundancy-policy options and uncapped lexical candidate support. Flat assembly skips merging disjoint singleton bundles. |
| [gateway.py](../carememory/src/carememory/gateway.py), `MemoryGateway.__init__`, `assemble` | Allows embedder reuse and forwards the redundancy-policy option. |
| [models.py](../carememory/src/carememory/models.py), `split_text_windows`, `ContextResult.assess_slot_values` | Adds bounded source-preserving prose windows and an opt-in check for explicitly requested normalized slots. |
| [search/embed.py](../carememory/src/carememory/search/embed.py), `Embedder.__init__` | Reports the ONNX session’s actual provider. The V2 implementation reports the first requested provider, so its provider field needs corroboration. |
| [ingest/slm.py](../carememory/src/carememory/ingest/slm.py), `_LocalHfExtractor.extract` | Routes malformed local-model extraction output to a low-confidence empty proposal. The historical simulation arm remains the one actually measured. |
| [reader.py](../carememory/src/carememory/reader.py), `answer_from_packet` | Adds an extractive reader that accepts authorized verbatim quotes and can return unanswered fields. Explicit missing-fact classification was added after the campaign. |
| [eval/orig_benches.py](../carememory/src/carememory/eval/orig_benches.py), public worker and runner | Adds optional uncapped BM25 and matched flat hybrid controls, plus a separate evidence JSONL. Legacy scoring and CSV columns are preserved. |
| [eval/extreme_horizon.py](../carememory/src/carememory/eval/extreme_horizon.py), `run_extreme_parity_horizon` | Persists monthly inputs, IDs, errors, token counts and latency. Target and exact packet criteria retain their original meaning. |
| [eval/track_b_eval.py](../carememory/src/carememory/eval/track_b_eval.py), `_chunk_accurate_row`, `run_public_track_b`, `_hf_token_count` | Bounds prose chunks, evaluates all 22 rows, records per-question results and chunk offsets, and measures both token counts on the same text. Reuses the embedder. |
| [eval/workflow_v3.py](../carememory/src/carememory/eval/workflow_v3.py) | Adds the authored ranking development comparison and the local reader pilot. |

No configuration file differs between the native freeze manifests. Main assembly keeps the `linear` default, 40 candidates per retrieval path, and existing vector floors. The public command enables the extra controls. Campaign orchestration and tests are listed in the input manifest. The current reader, workflow evaluator and regression-test file have later changes and should not be treated as byte-identical to the frozen run. [V2 freeze](../carememory/results/v3_campaign_2026-12-10/v2/native/sealed_freeze.json) · [V3 freeze](../carememory/results/v3_campaign_2026-12-10/v3/native/sealed_freeze.json) · [Verified V2 source archive](../carememory/results/v3_provenance/v2_source.zip)

## 3. Care Ledger, V1, archived V2, V2 replay and V3

| Shared suite | Care Ledger | V1 | V2 archive | V2 replay | V3 |
|---|---:|---:|---:|---:|---:|
| Temporal synthetic correctness, each budget | 64/64 | 32/64 | 64/64 | 64/64 | 64/64 |
| Governance | 160/160 | 152/160 | 160/160 | 160/160 | 160/160 |
| Short longitudinal history | 84/84 | 12/84 | 84/84 | 84/84 | 84/84 |
| Streaming | 21/21 | 8/11 | 11/11 | 11/11 | 11/11 |
| Healthcare analogue at 256 | 48/56 | 32/56 | 51/56 | 51/56 | 51/56 |
| Healthcare analogue at 512 | 48/56 | 48/56 | 56/56 | 56/56 | 56/56 |

Care Ledger streaming includes worker cases. The healthcare suite is authored analogue data. See Section 6 for public scores. [Care Ledger](../careledger/evidence/results.json) · [V1](../carememory/results/original_bench_parity/results.json) · [V2 archive](../carememory/results/original_bench_parity_v2/results.json) · [V2 replay](../carememory/results/v3_campaign_2026-12-10/v2/parity/results.json) · [V3](../carememory/results/v3_campaign_2026-12-10/v3/parity/results.json)

## 4. Extreme-horizon target and exact packet correctness

Target correctness requires the expected set of `plan-*` and `rule-*` IDs. Other IDs are allowed. Exact correctness compares all returned IDs against the expected set.

| Horizon | Care Ledger temporal checks | V1 target / exact | V2 archive target / exact | V2 replay target / exact | V3 target / exact |
|---|---:|---:|---:|---:|---:|
| 5 years | 120/120 | 2 / 0 of 120 | 5 / 0 of 120 | 5 / 0 of 120 | 120 / 59 of 120 |
| 10 years | 240/240 | 2 / 0 of 240 | 5 / 0 of 240 | 5 / 0 of 240 | 240 / 119 of 240 |
| 15 years | 360/360 | 2 / 0 of 360 | 5 / 0 of 360 | 5 / 0 of 360 | 360 / 179 of 360 |

The three extra IDs **belong to CareMemory V3’s monthly non-exact packets**, with each appearing in 61, 121 and 181 packets at the respective horizons. The fixture creates `recall-channel` as the shared guard of two separate orders, `recall` and `old-handoff`. They co-occur in V3's diagnostics up through the midpoint pre-revision checkpoint. End-of-horizon recall checks separately confirm the original handoff is absent and recall remains available. These counts are neither Care Ledger diagnostics nor evidence that a withdrawn handoff leaked at the final snapshot. V3 belief checks passed at all 720 checkpoints. Clinical multi-epoch assembly retained **4/4 at each horizon**. [V1 extended results](../carememory/results/extreme_horizon/extreme-long-horizon.json) · [V2 archive](../carememory/results/extreme_horizon_v2/extreme-long-horizon.json) · [V2 replay](../carememory/results/v3_campaign_2026-12-10/v2_horizon_retry/extreme-long-horizon.json) · [V3 checkpoint records](../carememory/results/v3_campaign_2026-12-10/v3/horizon/extreme-long-horizon.json)

## 5. Context tokens at comparable correctness

The headline **80 governed tokens** measure the separate final `service follow-up` request at each horizon. They do not measure the mean monthly packet. From V3's saved monthly `used_tokens`, using nearest-rank P95:

| Horizon | Target-correct monthly n | Mean | Median | P95 | Max | Exact subset n, all four statistics |
|---|---:|---:|---:|---:|---:|---|
| 5 years | 120 | 130.17 | 140 | 180 | 180 | 59, all 80 |
| 10 years | 240 | 130.08 | 140 | 180 | 180 | 119, all 80 |
| 15 years | 360 | 130.06 | 140 | 180 | 180 | 179, all 80 |

V2's saved long-horizon artifacts lack per-query packet token counts. Care Ledger also saves a separate terminal follow-up cost (149 tokens) and its temporal pass counts, rather than matching per-query packets. V2 replay's terminal values are 320/560/800. A cross-architecture long-horizon token distribution at equal target and governance fidelity cannot be recovered. V3’s monthly set has target correctness and a verified audit; the exact subset is a different population.

The shorter **INT-SYN-01** does preserve per-query costs at matched measured fidelity: each row has 64/64 correct with zero detached, obsolete or leaked items. Cells are **mean / median / P95 / max**.

| Budget | Care Ledger governed | V2 replay eRST | V3 eRST |
|---:|---|---|---|
| 256 | 139.50 / 139.5 / 147 / 147 | 205.31 / 238 / 256 / 256 | 205.31 / 238 / 256 / 256 |
| 512 | 139.50 / 139.5 / 147 / 147 | 279.39 / 275.5 / 502 / 508 | 279.39 / 275.5 / 502 / 508 |
| 1,024 | 139.50 / 139.5 / 147 / 147 | 325.73 / 275.5 / 889 / 966 | 325.73 / 275.5 / 889 / 966 |
| 2,048 | 139.50 / 139.5 / 147 / 147 | 325.73 / 275.5 / 889 / 966 | 325.73 / 275.5 / 889 / 966 |

V1 failed half the synthetic correctness checks and is outside this matched-fidelity comparison. These are recorded accounting tokens, not necessarily the tokens an LLM encoder receives. [Care Ledger trials](../careledger/evidence/trials.csv) · [V2 replay trials](../carememory/results/v3_campaign_2026-12-10/v2/parity/trials.csv) · [V3 trials](../carememory/results/v3_campaign_2026-12-10/v3/parity/trials.csv) · [Terminal probe implementation](../carememory/src/carememory/eval/extreme_horizon.py#L410)

## 6. Public retrieval at all budgets

Each cell lists hits at **256 / 512 / 1,024 / 2,048**. Denominators apply at each budget. Do not pool session, turn and string outcomes.

| Benchmark and scoring unit | Care Ledger governed | V1 | V2 archive / replay / V3 / flat hybrid | V3 uncapped BM25 |
|---|---|---|---|---|
| LoCoMo Cat 1–4, complete turns / 1,533 | 491 / 611 / 697 / 802 | 367 / 508 / 652 / 848 | 656 / 764 / 890 / 1,085 | 719 / 815 / 886 / 939 |
| LongMemEval answerable, complete sessions / 470 | 257 / 317 / 356 / 388 | 291 / 384 / 426 / 448 | 337 / 356 / 386 / 416 | 318 / 350 / 373 / 396 |
| MAB qa1, answer string / 100 | 68 / 84 / 93 / 96 | 71 / 83 / 90 / 96 | 83 / 93 / 98 / 99 | 77 / 88 / 95 / 97 |
| MAB qa2, answer string / 100 | 41 / 56 / 62 / 73 | 49 / 61 / 72 / 81 | 55 / 64 / 74 / 84 | 57 / 59 / 66 / 78 |
| LongMemEval unanswerable, empty packet / 30 | All 0 | All 0 | All 0 | All 0 |
| LoCoMo Cat 5, empty packet / 446 | All 0 | All 0 | All 0 | All 0 |

All **10,716** V3 CareMemory outcomes match the two V2 references and the flat hybrid on experiment, dataset, group, question ID, budget and metric. This is score equality, not a claim that packet text, latency or candidate order is identical. Controls contribute another 21,432 trials. The flat input has no authored discourse structure; the result shows no public score contribution from the graph in this setup. Uncapped lexical is competitive and leads LoCoMo at both smaller budgets. [Public audit](../carememory/results/v3_campaign_2026-12-10/public_score_audit.json) · [Trial evidence](../carememory/results/v3_campaign_2026-12-10/v3/parity/public-memory/analysis/comparative_evidence.jsonl)

## 7. E10 development ablation

Four authored histories were evaluated with the same ingestion, embedder (ONNX CPU), queries, packing and budgets (64, 96 and 128). The varied setting was redundancy policy: linear Jaccard suppression, none, suppression beginning at Jaccard 0.50, and that same suppression plus query-term coverage. The score is a pair of counts for complete packets and required record hits. Each policy scored **11/12 complete packets** and **22/24 required records**. The stored tuple `[11, 22]` is **two counts**, not a score of 11 divided by 22. All four failed the transport case at budget 64 by selecting the March note and missing both required records.

Linear was first in the ordered list passed to `max` and was the existing default. The tie yielded no evidence that linear was superior. E10 remains open and the explored policies were not tuned on public cases. [Development trial records](../carememory/results/v3_campaign_2026-12-10/workflow_retry.json)

## 8. Track B discourse evaluation

| EXT-DISC-01 arm, 20 authored patients | Rationale recall | Safety survival under tight budget |
|---|---:|---:|
| Hard-only | .35 | 1.00 |
| Soft expansion without shedding | 1.00 | .60 |
| Shedding without soft expansion | .35 | 1.00 |
| Full eRST | 1.00 | 1.00 |
| B4 temporal SQL | .80 | 1.00 |
| B5 hybrid | .35 | 1.00 |

This **reproduces V2**. Full versus hard-only rationale recall gave exact paired p=.000244; full versus soft without shedding for tight safety p=.007812. Full versus B5 recall difference was .65 with bootstrap interval [.45, .85]. No paired significance result for B4 was recorded. The 33/33 deep revision checks and 6/6 off-topic abstentions with 0/6 false abstentions are also reproductions. The new measurements are full public-row execution, tokenizer samples, public matched controls, the independent-of-generator authored pilot and ranking probes, and the long-chain per-packet trace. [V2 Track B replay](../carememory/results/v3_campaign_2026-12-10/v2/track_b/track_b_summary.json) · [V3 Track B](../carememory/results/v3_campaign_2026-12-10/track_b_retry/track_b_summary.json)

## 9. Native extraction

The extraction ablation uses five reused sealed-regression seeds, 10x noise and budget 700. Entries show bundle / decision / mean tokens. The final arm is **rules-derived simulation**, not actual SLM inference.

| Reader or retrieval arm | Oracle | Rules | Simulated SLM |
|---|---|---|---|
| eRST | 1.00 / 1.00 / 548.87 | 1.00 / 1.00 / 508.13 | .8667 / .8667 / 484.93 |
| eRST without closure | 1.00 / 1.00 / 513.53 | 1.00 / 1.00 / 449.06 | .8667 / .8667 / 435.20 |
| B1 chunked RAG | 1.00 / 1.00 / 578.40 | 1.00 / 1.00 / 552.80 | .8667 / .8667 / 535.07 |
| B2 rolling summary | 1.00 / .6667 / 432.67 | 1.00 / 1.00 / 419.33 | .8667 / .8667 / 414.73 |
| B3 filtered recency | 1.00 / 1.00 / 569.20 | 1.00 / 1.00 / 547.73 | .8667 / .8667 / 530.93 |

Revision and conflict recall were 1.00 for all three extraction modes. Stale, silent persistence, leakage and over-restriction rates were zero. Stub presence, deletion hash integrity, deletion verification, audit chain and audit attribution rates were 1.00. Maximum residual deletion hits were zero. Rejections per seed were 0 / 0 / .4. The simulated arm’s fidelity CI was [.7334, 1.0] in each method. The three recorded eRST/B1/B3 paired extraction comparisons per mode had no discordant seeds (p=1.0). Compression-curve used tokens at budgets 120/220/400/700/1,200 were oracle 120/204/396/425/425, rules 116/212/371/418/418, simulation 96/207/336/336/336. Their full-history counts were 974/829/784 respectively.

Across the separate oracle noise sweep, full eRST, no-closure and B3 stayed at 1.00 bundle and decision at 0x/10x/100x. B1 scored 1.00/.9333/1.00 for both measures, also seen in the V2 replay. B2 bundle was 1.00/1.00/.20 and decision .6667/.6667/.0667. Complete dev and sealed metrics, per-method confidence intervals, paired tests and all compression columns remain in the [native summary](../carememory/results/v3_campaign_2026-12-10/v3/native/eval_summary.json). [Native report](../carememory/results/v3_campaign_2026-12-10/v3/native/eval_report.md) · [Matched V2 native](../carememory/results/v3_campaign_2026-12-10/v2/native/eval_summary.json)

## 10. Actual local reader and failure classes

The frozen main pilot used cached **Llama-3.2-1B-Instruct** on CUDA (embedding search used CPU), four authored histories, three questions each, budget 96, two retrieval arms and eight model calls. The saved outputs agree across arms. The artifact preserves validated quotes and invalid-response flags. It does not preserve the raw failed generations.

| History | Answer excerpts that passed | Unanswerable result |
|---|---|---|
| Schedule | “after lunch”, “Wednesday” | Quoted “no time was agreed” as an answer |
| Access | “portable ramp”, “large print” | Quoted that the code “was not recorded” as an answer |
| Delivery | Both absent from final output despite source retrieval | Same call was invalid. No validated excerpt or intentional abstention |
| Interpreter | “Bengali”, “video interpreter” | Quoted “No interpreter name was entered” as an answer |

Per arm, retrieval included the labelled supporting record for **8/8** answerables. All **9/9** emitted quotes passed record-ID and verbatim-span validation. Six cited the expected positive source and answered correctly (6/8 answerables). Three came from genuine notes documenting absence and failed the answer/abstention decision. Explicit abstention passed **0/4**. The one invalid response affected three questions; the saved fields do not establish its precise parse or validation error. The later optional missing-fact format and simplified retry both produced invalid results on all eight calls and scored 0/8 answerable and 0/4 explicit abstention per arm. They are subsequent diagnostic runs, distinct from the frozen main pilot. [Frozen pilot outputs and model hashes](../carememory/results/v3_campaign_2026-12-10/workflow_retry.json) · [Follow-up](../carememory/results/v3_abstention_followup/workflow.json) · [Follow-up retry](../carememory/results/v3_abstention_followup/workflow_retry.json)

## 11. EventQA adapter and scoring

The adapter adds lossless, 240-regex-token windows for prose, with line/sentence breaks preferred. The old sampled EventQA rows 7–9 were one oversized chunk each; V3 produces 279/275/287. Different dataset families keep different ingestion structures. The 22-row Track B result includes multiple dataset families and is not a 2,000-question EventQA score.

| Source | n | Full-string hits at 512 | Full-string hits at 2,048 |
|---|---:|---:|---:|
| EventQA full | 500 | 0 | 1 |
| EventQA 65,536 | 500 | 0 | 0 |
| EventQA 131,072 | 500 | 0 | 0 |
| RULER qa1 | 100 | 95 | 99 |
| RULER qa2 | 100 | 70 | 91 |
| LongMemEval source family | 300 | 37 | 59 |

The scorer searches for a lowercase gold answer string in rendered evidence. A gold paraphrase, full sentence or synthesis may be absent even when useful evidence is present. Conversely, a matching string can appear without adequate support for a decision. No semantic reader score was collected here. The separate LongMemEval >200-character diagnostic scored 0/22 both ways at 512 and does not establish equivalence. [Chunk index, trials and scoring telemetry](../carememory/results/v3_campaign_2026-12-10/track_b_retry/track_b_summary.json)

## 12. Runtime and resources

The Windows run used an Intel host and the existing RTX 3050. The orchestrator ran native/reader, parity, Track B and horizon lanes concurrently. Resource contention, provider selection and work counts differed, so the measurements below describe executed runs and do not isolate speedups.

| Stage | Observed environment and result |
|---|---|
| Exact public parity | ONNX CUDA pre-encoding, six workers. V3 public stage 1,702.8 s for 32,148 trials including controls; V2 replay 637.6 s for 10,716. Whole parity process 1,713.425 vs 669.924 s. |
| V3 versus V2 replay horizon | V3 actual ONNX CPU fallback. The V2 retry artifact lists CUDA because V2 reports the first requested provider. Its log contains six CUDA provider initialization failures, so the artifact label is not evidence of GPU execution. V3 mean/P95 7.599/10.926, 11.183/17.940, 7.802/11.624 ms; V2 replay 27.701/38.896, 46.406/82.225, 67.860/134.882 ms. These include terminal probes and different packet sizes. |
| Track B | V3 successful retry used CUDA and disabled Python heap tracing. Default-history P50/P95 110.855/313.376 ms vs 171.915/1,107.04 with history enabled. The default distribution contains all queries; the enabled arm is a sampled subset. V2 archive observed 105.29 MB traced heap and V3 has no comparable heap measurement. V3 HF/regex ratio 1.4938, n=2,000. |
| Native | `auto` requested, CPU fallback warnings during the campaign. V3 118.696 s and V2 266.015 s in concurrent lanes. Provider warnings and elapsed seconds do not establish a controlled speedup. |

[V3 parity log](../carememory/results/v3_campaign_2026-12-10/v3_parity.log) · [V2 parity log](../carememory/results/v3_campaign_2026-12-10/v2_parity.log) · [V3 horizon log](../carememory/results/v3_campaign_2026-12-10/v3_horizon.log) · [V2 horizon retry log](../carememory/results/v3_campaign_2026-12-10/v2-horizon-retry.log) · [Track B retry log](../carememory/results/v3_campaign_2026-12-10/track-b-retry.log)

## 13. Failed stages and recovery

| Initial stage | Failure | Successful retry and changes |
|---|---|---|
| V2 horizon, exit 1 | ONNX allocator failed on a 44,826,624-byte buffer under concurrent load | Verified V2 snapshot, same 5/10/15 years and stride 1, fresh output directory, separate invocation after pressure eased. No baseline source/config change. |
| V3 workflow, exit 1 | Windows paging-file error 1455 loading model weights | Same cached model snapshot and frozen reader, same scoring and budget, fresh output, separate invocation. The pinned reader dependency directory was used again. |
| V3 Track B, exit 4294967295 | Original profiling process was stopped after the run became impractically slow | Fresh output and same cases/scorer. Wrapper preloaded the installed CUDA DLLs, disabled heap profiling, and marked heap use unmeasured. This was an execution-configuration change. |

The original logs and exit codes were preserved. The evaluated source manifest was rechecked during reconciliation. The Windows pipe failure from the **earlier interrupted campaign** is outside these three failures. The completed Track A stage used the six-worker setting successfully. [Initial commands](../carememory/results/v3_campaign_2026-12-10/inputs.json) · [Recovered commands and hashes](../carememory/results/v3_campaign_2026-12-10/completion.json) · [Track B wrapper](../scripts/run_track_b_without_heap.py) · [Interrupted campaign note](../carememory/results/v3_execution/STATUS.md)

## 14. Issue status and evidence

Status describes the completed evidence scope. The available CareMemory material identifies E05/E10/E11/E16 but does not supply a complete authoritative E01–E18 mapping. Unmapped IDs are individually accounted for as unverified. They cannot be assigned to successful tests by resemblance.

| ID | Status | Evidence and boundary |
|---|---|---|
| E01, E02, E03, E04 | Unverified | No definition-to-artifact mapping in the available CareMemory run records. |
| E05 | Open | Public empty packets 0/30 and 0/446. Main reader explicit abstention 0/4 per arm; follow-up failed. Sections 6 and 10. |
| E06, E07, E08, E09 | Unverified | No definition-to-artifact mapping. |
| E10 | Open | Development tie across all policies and V1 high-budget gap persists. Sections 6 and 7. |
| E11 | Partial | Latency and tokenizer ratio recorded. Matched memory and controlled latency comparisons remain unavailable. Section 12. |
| E12, E13, E14, E15 | Unverified | No definition-to-artifact mapping. |
| E16 | Partial | Track B runner labels its public coverage and telemetry E11/E16. The saved run covers all rows and tokenizer samples; the truncation diagnostic has no hits and does not establish equivalence. A more specific E16 acceptance criterion is absent. |
| E17, E18 | Unverified | No definition-to-artifact mapping. |
| CM-BUG-01 | Resolved on tested regression scope | V2 slice repair retained: 64/64 synthetic at each budget and 84/84 shorter temporal queries. V3 target recovery addresses the separate long chain failure; exact packets remain partial. |
| CM-BUG-02 | Resolved on tested streaming cases | V2 ranking/packet change retained at 11/11 vs V1's 8/11. The V3 comparison does not isolate the original remediation mechanism. |
| CM-BUG-03 | Resolved for unconditional history counting | Full-history accounting is opt-in and observed as a separate measurement. Broader latency superiority remains unverified. |
| CM-BUG-04 | Partial | Compact rendering and earlier tight-budget recovery are retained. Uncapped lexical wins LoCoMo at 256/512 and V3 has no public gain over V2. |
| CM-BUG-05 | Open | Same evidence as E05. |
| CM-BUG-06 | Partial | Role-bound consent and rules recovery are supported on the tested fixtures. Native rules reach 1.00; real-model extraction and new note styles remain unverified. |

[Historical bug definitions](evalruns.md#6-sourced-bug--logic-gap-backlog-for-v2-iteration) · [V2 and V3 ledger entries](evalruns.md#9-v2-remediation-evaluation-runs-2026-12-10)

## 15. Research claims

- **Supported**: Better target recovery on the measured long-chain fixture; retained governance and public retrieval scores; fixture-specific benefit of discourse expansion and shedding against specified ablation arms; feasible prose chunking and token-ratio measurement.
- **Conditional**: V3 compares favorably with some archived baselines on specific datasets and budgets. Controls and scoring protocol materially affect the interpretation. The long-chain repair improves target correctness, while other valid context can remain. Exact minimal packets and lower token cost at equal fidelity require their own comparison.
- **Unsupported**: General superiority over temporal SQL or other typed graphs, improved ordinary public retrieval relative to V2, semantic EventQA accuracy, reliable conversational abstention, learned extraction quality, attributable speedups, and clinical decision improvement. The successful execution audit does not settle these research questions.

## 16. Independent holdout and generalization requirements

Use independently authored histories, questions and supporting-record labels, split by patient or conversation. Vary note wording, timeline and dependency shape. Include near-miss entities or dates, withheld evidence, contradictions, missing facts, and facts requiring multiple visits. Keep the source and scoring rules frozen before opening the holdout. Preserve used test sets as regression evidence and use fresh cases after changes prompted by held-out failures.

Score retrieval, citation provenance, answer support and intentional abstention independently. Establish false-abstention and unsupported-answer rates with enough independent cases and uncertainty intervals. Compare against competent typed storage and a matched flat retriever under equal fidelity and execution conditions. Real-world clinical usefulness requires separate validation on appropriately governed records. The current campaign contains no independently authored clinical holdout and makes no claim about performance on real patients.
