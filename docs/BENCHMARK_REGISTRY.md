# Preview benchmark registry

Design only. No new benchmark scores. B00 fixture and source digests in preview/baseline.json. Freeze exact versions, licenses and splits before each run.

### 15. Full benchmark registry (design now, run advanced research after integration)

Maintain four lanes, never collapse them into a single leaderboard. `Legacy` reproduces our exact historical retrieval scoring; `Native` executes the official benchmark as published; `Controlled-local` matches reader/tokenizer/hardware/inputs and reports deviations; `Harness` evaluates workflows and state, not only QA. No use of private patient data in any public scorer or vendor service. Public datasets may have use/redistribution restrictions; no automatic downloading credentialed EHR or uploading to remote judge. Offline local judge or deterministic scorer plus independently annotated review, with clear protocol deviations. Official cloud-dependent scores are reference-only, not locally reproduced. Freeze train/dev/test split, prompt, dataset checksum, corpus unit, source-ID mapping and scorer before running. The public sets already examined are diagnostics, not sealed holdout.

#### 15.1 Frozen legacy and internal gates

| ID | Exact purpose / scoring | Action |
|---|---|---|
| INT-SYN-01 / SQL / VEC | 8 held-out seeds 100–107; 16 trajectories; 64 cases/method×budget, governed head+guard, no conflicting peer/forbidden leak; dev seed 1 | preserve legacy baselines, test 256/512/1024/2048 |
| INT-GOV-01 | 160 assertions = 96 access + 24 conflict + 8 audit + 32 delete | full regression |
| INT-LH-01 | 6/12/24-month, 84 temporal + Care Ledger 30 worker actions | memory plus actual execution separately |
| INT-STR-01 | authored 180-day replay, 21 Care Ledger / 11 CareMemory checks | preserve differing scopes |
| INT-ST-01 / INT-BR-01 | state-machine probes, browser smoke | rerun applicable, extend current workflows |
| Native S1–S7 | 0x/10x/100x noise; dev seeds 100–104, prior sealed 200–204, budget 700, oracle/rules/SLM simulation | verify source lock, do not describe rules-based SLM simulation as actual local-model inference |
| HA-01/02 | 56 authored healthcare analogue cases at 256/512, not official MedMemoryBench/ESL/LongMedBench | preserve separate labels |
| EXT-DISC-01 | n=20 authored rationale/mandatory safety ablations | reproduce, then independent held-out cases |
| EXT-LH-01 / EXT-LH-CLINICAL-01 | 5/10/15-year synthetic histories; target vs exact vs believed_at; clinical multi-epoch | preserve; measure real tokens and scale separately |
| PB-LME | LongMemEval-S cleaned 500: 470 answerable, 30 unanswerable, all gold session IDs/empty packet | frozen old adapter, no generation; compare v1/v2/v3/flat |
| PB-LCM | LoCoMo 1,986 raw, 1,533 evaluated Cat1–4, 7 excluded documented; Cat5 446; all gold turn IDs/empty packet | preserve exact exclusions; native scores separate |
| PB-MAB | old RULER QA1/QA2 100 each, gold substring in evidence, binary question limitation | retain; corrected full native adapter separately |
| Reader v3/v3.1 | 12-case actual/oracle, constraints, format and semantic outcomes | re-run baseline with exact model; do not tune on these and call independent |

#### 15.2 Public memory and agent benchmarks

Priority P0 = first full research campaign after harness; P1 = next once adapters/cost verified; P2 = broader coverage/discovery. Some entries from prior discussion are research leads, not verified access or exact official variants; validate paper, code, dataset, split, license, scoring before scheduling. No assertion of exhaustiveness. For every suite use native chronological semantics where provided; do not fabricate missing time or clinical relations. For every suite also perform eRST activation audit in §19, including `not_applicable` on non-discourse workloads.

| Benchmark | Capability and use | Priority / source |
|---|---|---|
| LongMemEval-S | answer accuracy, extraction, multi-session, time, updates, abstention; all 500 in native, legacy 470+30 separately | P0 [official](https://github.com/xiaowu0162/LongMemEval) |
| LongMemEval-M | larger histories; scale | P1 same repository |
| LoCoMo | long dialogue, multi-hop/temporal/adversarial; official category scoring | P0 [official](https://snap-research.github.io/locomo/) |
| MemoryAgentBench | accurate retrieval (all EventQA/RULER), test-time learning, long-range understanding, conflict resolution/forgetting; official incremental ingestion & per-subset scorer | P0 [official](https://github.com/HUST-AI-HYZ/MemoryAgentBench) |
| BEAM benchmark | 100K/1M/10M scale, abilities; start one feasible size, then 1M/10M with full denominator or explicitly subset | P1 [Mem0 runner](https://github.com/mem0ai/memory-benchmarks) |
| HaluMem | memory extraction, updates, hallucination at answer stage | P0 [paper](https://arxiv.org/abs/2511.03506) |
| MemoryArena | interdependent multi-session agent tasks, tool-dependent action success | P0 [paper](https://arxiv.org/abs/2602.16313) |
| Mem2ActBench | memory-grounded tool arguments | P1 verify dataset/version |
| EverMemBench | evolving conversation | P1 verify source |
| LoCoMo-Plus | implicit association/constraints | P1 verify source |
| ConvoMem, MemBench, REALTALK | factual/reflective and authentic multi-session memory | P2 verify sources individually |
| DialSim, DMR, MSC, Conversation Chronicles | dialogue simulation and continuity | P2 verify dataset/task variants |
| AMA-Bench, LongMemEval-V2, MemoryBench, StreamMemBench, EvoMemBench, DolphinBench, LifeBench, STATE-Bench, AgentLongBench, MemARENA | agent histories, evolving and stateful memory, feedback and tool use | P2 discovery leads, not established equivalent tests |
| PersonaMem v1/v2/v3, PrefEval | preference evolution, implicit personalization, deletion/forgetting | P1 v2; others P2; not clinical authority |
| AbstentionBench | answerability and abstention | P0 verify exact task split |
| RAGTruth, RGB | grounded generation and noise robustness | P1 |
| LMEB | embedding retrieval | P2 |
| HotpotQA, MuSiQue, 2WikiMultiHopQA | multi-hop evidence reasoning | P2 |
| RULER, LongBench, InfiniteBench | long-context retrieval/processing controls, not memory alone | P2 |
| EvalMem | operation-level failure diagnosis | P1 [lead](https://arxiv.org/abs/2609.22231) |

MemoryAgentBench native run must use all accessible tracks with official protocols, not force every task into string-in-retrieval. EventQA: ingest original structured events/source spans, use native reader/substring scoring of final answer; separately inspect evidence adequacy, binary reasoning, chunk mapping. RULER static context may contain no rhetorical links; report this, not invented edges. TTL evaluates learning/skill behavior, CR conflicting knowledge, LRU global reasoning; cannot use oracle answer/metadata not available to competitors.

#### 15.3 Medical, clinical and healthcare benchmarks

| Benchmark | Target and boundary | Priority / evidence |
|---|---|---|
| MedMemoryBench | personalized longitudinal memory, official synthetic trajectories | P0 [paper](https://arxiv.org/abs/2605.11814), [official repository](https://github.com/AQ-MedAI/MedMemoryBench) |
| LongMedBench | cross-visit EHR reasoning; notes/events/context comparison | P1 [MICCAI](https://papers.miccai.org/miccai-2026/0593-Paper4292.html); MIMIC access/licensing may block raw corpus; no bypass |
| ESL-Bench | health measurement/event sequence, trend and explanation | P1 verify official release, distinguish HA analogue |
| Health Memory Arena | consolidated healthcare memory tracks | P1 [official](https://healthmemoryarena.ai/en), pin published metrics and access |
| MedAgentBench | clinical tool tasks against simulated FHIR EHR, 300 original tasks | P1 [official](https://stanfordmlgroup.github.io/projects/medagentbench/) |
| MedAgentBench v2 | multi-step EHR tasks and memory from failure | P1 [paper](https://pubmed.ncbi.nlm.nih.gov/41758153/); sandbox EHR only, no patient deployment |
| HealthBench | healthcare dialogue quality and safety, local judge adaptation | P1 [OpenAI](https://openai.com/index/healthbench/) |
| MedHELM | broader clinical model evaluation | P2 verify current tasks and access |
| MedHall-Bench, MedHarm-Bench, MetAgentBench, MedTEMPO-Bench | hallucination, harmful behavior, clinical agent and temporal reasoning research leads | P1 official HMA tracks, pin exact dataset versions and access |
| GLE-Bench (proposed internal name) | independently authored governed longitudinal evidence: dependencies, exceptions, revisions, as-of, rationale, conflicts, absence, compression, revocation, extraction noise and workflow grounding | P0; no public status claimed |
| Longitudinal Chronic Care Harness Benchmark (proposed) | synthetic multimodal streams, state transitions, action authority, phone sync and doctor workflow | P0 integration gate, independent test authors later |

Medical benchmark task success is not evidence that the product may diagnose, prescribe or act on real patients. If a benchmark demands clinical actions, run only sandboxed synthetic tools in an evaluation-only profile; never enable them in product. Report refusal due to product scope separately from a benchmark task failure, and follow official scoring for external comparisons.

#### 15.4 Tool, runtime, safety and mobile benchmarks

| Evaluation | Metric / protocol |
|---|---|
| BFCL (Berkeley Function Calling Leaderboard) | function choice, schema/argument validity, multi-turn behavior; pin version |
| τ-bench / τ²-bench | policy-bound tool use and user coordination, simulated domains |
| ToolSandbox | stateful tool operations and dependency order |
| AgentDojo | untrusted tool data / prompt injection and policy resistance |
| MemoryArena / Mem2ActBench | memory-conditioned action arguments and sequential success |
| MedAgentBench | sandboxed healthcare actions, separate safety metrics |
| Custom fault-injection | unauthorized action, stale basis, replay, crash, revocation, erasure, tool failure, resource cap, no-network, offline sync |
| Device benchmark | actual phone SoC/OS/backend/model hash; cold/warm RAM/PSS/VRAM, first token, prefill/decoding, latency, storage, battery and heat, sustained workloads; no OOM on defined cases |
| Ingestion/ASR/OCR | field exact/normalized match, units/dose critical error, provenance, WER and entity accuracy in Hindi/English/Hinglish; source review catches errors |
| Analytics and UX | numerical oracle agreement, coverage, false trend detections, report fidelity, notification burden, task success and accessibility; clinician usefulness requires independent review |
