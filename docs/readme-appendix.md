# Long Horizon Agentic Harness for Chronic Care — Evaluation Appendix

This appendix supports [the main README](../README.md) with full multi-budget matrices, per-category breakdowns, noise-sweep ablations, configured-versus-actual resource measurements, diagnostic failure counts, and pinned dataset/model checksums across both local memory implementations evaluated in this repository:

- **Care Ledger** ([`careledger/`](../careledger/)): Relational bitemporal SQLite/PostgreSQL store + hard dependency closure + BM25 ranker + simulated follow-up `outbox` worker (`RUN-CL-*`).
- **CareMemory (`eRST`)** ([`carememory/`](../carememory/)): Locally encrypted SQLite (`AES-256-GCM` per-CSU with out-of-DB key destruction), SHA-256 hash-chained audit log, FTS5 + local ONNX CUDA `all-MiniLM-L6-v2` RRF retrieval, and eRST dependency graph closure (`RUN-CM-PARITY-01`, `RUN-CM-NATIVE-01`).

All public-memory (`PB-*`) and healthcare-analogue (`HA-*`) runs execute with **zero generative LLM calls** (`generative_model_calls = 0`) and measure **gold evidence containment** or **empty-packet abstention**, never end-to-end free-text QA accuracy (`not measured`). Percentage-point differences are written as **`pp`**.

---

## 1. Internal Synthetic Bitemporal & Closure Suite (`INT-SYN-01`, `INT-SQL-01`, `INT-VEC-01`)

**Setup**: 8 held-out seeds (`100..107`) × alternating `transport`/`handover` templates × `noise in {12, 48}` = 16 trajectories and **`n = 64` queries per method × budget** (`before`, `late`, `corrected`, `current`; 1,000-resample patient bootstrap 95% CIs).  
**Sources**: [evidence/results.json](../careledger/evidence/results.json), [evidence/temporal/results.json](../careledger/evidence/temporal/results.json), [evidence/vector/results.json](../careledger/evidence/vector/results.json), [carememory Parity results.json](../carememory/results/original_bench_parity/results.json).

| Configured Budget | Method | Correct Rate [95% CI] | Detached Rule Rate | Obsolete Version Rate | Access Leaks | Actual Mean Tokens | Mean Latency (ms/Q) |
|---:|---|---:|---:|---:|---:|---:|---:|
| **256** | Care Ledger (`governed`) | **1.0000** [1.0, 1.0] | **0.0000** | 0.0000 | 0 | **139.50** | 1.67 |
| 256 | Temporal SQL control (`temporal_join`) | **1.0000** [1.0, 1.0] | **0.0000** | 0.0000 | 0 | **139.50** | 6.58 |
| 256 | `carememory v1` (`eRST`) | **0.5000** [0.5, 0.5] | **0.0000** | 0.0000 | 0 | 233.19 | 11.33 |
| 256 | `carememory v1` (`eRST_no_closure`) | 0.0469 | 0.4531 | 0.0000 | 0 | 238.11 | — |
| 256 | BM25 (`k=12`) | 0.0625 [0.0, 0.156] | 0.3906 | 0.1406 | 0 | 229.31 | 2.26 |
| 256 | MiniLM Vector (`k=12`, CPU) | 0.0625 [0.0, 0.156] | 0.7812 | 0.0000 | 0 | 209.30 | — |
| 256 | Care Ledger No-Closure (`ablation`) | 0.0000 [0.0, 0.0] | 1.0000 | 0.0000 | 0 | 77.50 | 1.65 |
| Unbounded | Full History (`history`) | 1.0000 [1.0, 1.0] | 0.0000 | 0.0000 | 0 | 1,187.20 | 2.09 |
| **512** | Care Ledger (`governed`) | **1.0000** [1.0, 1.0] | **0.0000** | 0.0000 | 0 | **139.50** | 1.55 |
| 512 | `carememory v1` (`eRST`) | **0.5000** [0.5, 0.5] | **0.0000** | 0.0000 | 0 | 443.48 | 8.71 |
| 512 | `carememory v1` (`eRST_no_closure`) | 0.1875 | 0.3125 | 0.0000 | 0 | — | — |
| 512 | BM25 (`k=12`) | 0.3750 [0.375, 0.375] | 0.5000 | 0.2344 | 0 | 440.84 | — |
| 512 | MiniLM Vector (`k=12`, CPU) | 0.3750 [0.375, 0.375] | 0.5625 | 0.0000 | 0 | 446.38 | — |
| **1024** | Care Ledger (`governed`) | **1.0000** [1.0, 1.0] | **0.0000** | 0.0000 | 0 | **139.50** | 1.60 |
| 1024 | `carememory v1` (`eRST`) | **0.5000** [0.5, 0.5] | **0.0000** | 0.0000 | 0 | 715.98 | 9.17 |
| 1024 | `carememory v1` (`eRST_no_closure`) | 0.3750 | 0.1250 | 0.0000 | 0 | — | — |
| 1024 | BM25 (`k=12`) | 0.6406 [0.516, 0.766] | 0.2344 | 0.0781 | 0 | 660.52 | — |
| 1024 | MiniLM Vector (`k=12`, CPU) | 0.6406 [0.531, 0.781] | 0.3594 | 0.0000 | 0 | 669.89 | — |
| **2048** | Care Ledger (`governed`) | **1.0000** [1.0, 1.0] | **0.0000** | 0.0000 | 0 | **139.50** | 1.55 |
| 2048 | `carememory v1` (`eRST`) | **0.5000** [0.5, 0.5] | **0.0000** | 0.0000 | 0 | 871.67 | 9.26 |
| 2048 | `carememory v1` (`eRST_no_closure`) | 0.5000 | 0.0000 | 0.0000 | 0 | — | — |
| 2048 | BM25 (`k=12`) | 0.6406 [0.516, 0.781] | 0.2344 | 0.0781 | 0 | 660.52 | — |
| 2048 | MiniLM Vector (`k=12`, CPU) | 0.6406 [0.516, 0.766] | 0.3594 | 0.0000 | 0 | 669.89 | — |

### Bitemporal API Split Inside `carememory v1`

On identical trajectories, `carememory v1` passes **100%** on direct bitemporal state APIs (`bitemporal_direct_api: {before_true_at: 1, late_believed_at: 1}`), while unified `assemble(t, x)` fails **100%** on `before` and `late` (`0.0000`) and passes **100%** on `corrected` (`1.0000`) and `current` (`1.0000`) across all 4 budgets, capping overall `INT-SYN-01` correctness at `0.5000`.

---

## 2. Internal Governance, Multi-Year Campaign, and Streaming (`INT-GOV-01`, `INT-LH-01`, `INT-STR-01`)

**Sources**: [evidence/governance.json](../careledger/evidence/governance.json), [evidence/long-horizon.json](../careledger/evidence/long-horizon.json), [evidence/streaming.json](../careledger/evidence/streaming.json), [carememory Parity governance.json](../carememory/results/original_bench_parity/governance.json), [carememory Parity long-horizon.json](../carememory/results/original_bench_parity/long-horizon.json), [carememory Parity streaming.json](../carememory/results/original_bench_parity/streaming.json).

| Suite | Sub-check / Horizon | Care Ledger (`harness/`) | `carememory v1` (`carememory/`) | Verified Divergence Cause |
|---|---|---:|---:|---|
| **`INT-GOV-01`** (`n=160`) | Access scoping & secret withholding | **96 / 96** | **96 / 96** | Equal (`0` leaks of `"cobalt marigold"` after `"sensitive"` -> `"hiv"` mapping) |
| **`INT-GOV-01`** | Conflict opening & corroboration | **24 / 24** | **24 / 24** | Equal |
| **`INT-GOV-01`** | Audit log & role 403 boundary | **8 / 8** | **8 / 8** | Equal |
| **`INT-GOV-01`** | Historical tombstone & deletion | **32 / 32** | **24 / 32** | All 8 failures occur on `t=1, x=1` historical governor stub query because `initial` was closed in place during revision |
| **`INT-LH-01`** (`6m`, `175d`) | Bitemporal replay checks | **12 / 12** (`149` tok vs `1,156` hist) | `assemble`: **4 / 12** · `believed_at`: **12 / 12** (`500` tok vs `685` hist) | Same in-place revision closure in `assemble(t, x)` |
| **`INT-LH-01`** (`12m`, `355d`) | Bitemporal replay checks | **24 / 24** (`149` tok vs `2,044` hist) | `assemble`: **4 / 24** · `believed_at`: **24 / 24** (`500` tok vs `1,297` hist) | Constant governed packet vs linear history growth |
| **`INT-LH-01`** (`24m`, `715d`) | Bitemporal replay checks | **48 / 48** (`149` tok vs `3,820` hist) | `assemble`: **4 / 48** · `believed_at`: **48 / 48** (`500` tok vs `2,521` hist) | `recall_bundle_verified = True` across all 3 horizons |
| **`INT-LH-01`** | Durable worker outbox (`engine.dispose()`) | **30 / 30** (`5 + 8 + 17` actions) | `N/A` (memory-only layer) | `carememory` omits task/outbox worker daemon |
| **`INT-STR-01`** | 180-day streaming checks | **21 / 21** (incl. HTTP/worker/audit) | **8 / 11** (memory/policy/conflict parity) | 3 failures: Day 120 `assemble(86, 89)`, Day 120 `assemble(86, 90)` under 32 distractors, Day 180 `assemble(180, 180)` (`-b.score / tokens` ranking penalty) |

*(Worker state-machine probes `INT-ST-01` flagged 3 edge cases in Care Ledger — expired unreclaimed `attempt=1` lease completion, duplicate resolution requeuing `waiting -> pending`, and `409 Conflict` when quoted evidence is deleted mid-discrepancy; documented in [state-machines.md](state-machines.md) and `N/A` in `carememory`.)*

---

## 3. Authored Healthcare Benchmark Analogues (`HA-02`, `n = 56` Queries per Cell)

**Setup**: 8 synthetic seeds (`0..7`), `check-in` scenario + 4 monitoring observations (`device`, `first`, `second`, `comment`), **7 tasks × 8 seeds = 56 queries**.  
**Sources**: [evidence health_comparative.json](../careledger/evidence/public-memory/analysis/health_comparative.json), [carememory health_comparative.json](../carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json).

| Budget | Method | `MedMemory` Upd (`n=8`) | `MedMemory` Loc (`n=8`) | `ESL` Lookup (`n=8`) | `ESL` Trend (`n=8`) | `ESL` Explain (`n=8`) | `LongMed` Inst (`n=8`) | `LongMed` Inst+Obs (`n=8`) | Total (`n=56`) | Mean Tok (Med / ESL / LongMed) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 256 | Care Ledger (`governed`) | **8** | **8** | 8 | 8 | **8** | **8** | 0 | **48 / 56** (85.7%) | 141.5 / 186.7 / 149.0 |
| 256 | `carememory v1` (`eRST`) | **8** | 0 | 8 | 8 | 0 | **8** | 0 | 32 / 56 (57.1%) | 220.7 / 230.7 / 216.0 |
| 256 | `eRST_no_closure` | 0 | 0 | 8 | 8 | 0 | 0 | 0 | 16 / 56 (28.6%) | 239.4 / 214.0 / 249.7 |
| 256 | BM25 (`k=12`) | 0 | 0 | 8 | 8 | 8 | 0 | 0 | 24 / 56 (42.9%) | 198.1 / 231.0 / 215.5 |
| 256 | MiniLM Vector (`k=12`) | 0 | 1 | 8 | 8 | 8 | 0 | 0 | 25 / 56 (44.6%) | 203.8 / 231.3 / 219.9 |
| 256 | Care Ledger (`ablation`) | 0 | 0 | 8 | 8 | 8 | 0 | 0 | 24 / 56 (42.9%) | 79.5 / 186.7 / 87.0 |
| 512 | Care Ledger (`governed`) | **8** | **8** | 8 | 8 | **8** | **8** | **0** | **48 / 56** (85.7%) | 141.5 / 186.7 / 149.0 |
| 512 | `carememory v1` (`eRST`) | **8** | **0** | 8 | 8 | **8** | **8** | **8** | **48 / 56** (85.7%) | 448.6 / 483.9 / 500.3 |
| 512 | `eRST_no_closure` | 0 | 0 | 8 | 8 | 8 | 0 | 0 | 24 / 56 (42.9%) | 454.3 / 472.9 / 500.7 |
| 512 | BM25 (`k=12`) | 0 | 3 | 8 | 8 | 8 | 0 | 0 | 27 / 56 (48.2%) | 454.3 / 492.4 / 477.4 |
| 512 | MiniLM Vector (`k=12`) | 0 | 4 | 8 | 8 | 8 | 0 | 0 | 28 / 56 (50.0%) | 458.6 / 491.0 / 491.0 |
| 512 | Care Ledger (`ablation`) | 0 | 0 | 8 | 8 | 8 | 0 | 0 | 24 / 56 (42.9%) | 79.5 / 186.7 / 87.0 |

Note: `LongMed` `Inst+Obs` (`8/8` at 512 in `carememory v1` vs `0/8` in Care Ledger) fails in Care Ledger by architectural rule (`heads` excludes `observation` candidates for `reviewer`) rather than token exhaustion, whereas `carememory v1` fails `Inst+Obs @ 256` (`0/8`) and `ESL Explain @ 256` (`0/8`) from bundle packing + ~20-token metadata headers per bundle.

![Synthetic closure detachment (INT-SYN-01 @ 256) and healthcare analogue task breakdown (HA-02 @ 512) across Care Ledger and CareMemory.](assets/fig1_governance_and_health_analogues.png)

---

## 4. `carememory` Native `S1–S7` Multi-Seed Noise Sweep & Extractor Ablation (`RUN-CM-NATIVE-01`)

**Setup**: 7 clinical scenarios (`S1–S7`), sealed seeds `[200..204]` (`n=5`), dev seeds `[100..104]`, configured budget `700`, freeze digest `5e8e6fe23318d1627756434c9bccb620cacf96d4d923d4732be91264c8b8f283` (`verified=True`).  
**Sources**: [carememory eval_report.md](../carememory/results/eval_report.md), [eval_summary.json](../carememory/results/eval_summary.json), [sealed_freeze.json](../carememory/results/sealed_freeze.json).

### 4.1 Sealed Noise Sweep (Oracle Ingestion, Budget = 700)

| Cohort & Noise Scale | `eRST` Bundle / Dec (Tok) | `eRST_no_closure` Bundle / Dec (Tok) | `B3` Filtered Recency Bundle / Dec (Tok) | `B1` Chunked RAG Bundle / Dec (Tok) | `B2` Rolling Summary Bundle / Dec (Tok) |
|---|---:|---:|---:|---:|---:|
| Sealed `0x` (`13` events) | **1.0000** / **1.0000** (669.3) | 1.0000 / 1.0000 (645.6) | 1.0000 / 1.0000 (370.9) | 1.0000 / 1.0000 (476.6) | 1.0000 / 0.6667 (288.3) |
| Sealed `10x` (`33` events) | **1.0000** / **1.0000** (667.3) | 1.0000 / 1.0000 (672.6) | 1.0000 / 1.0000 (569.2) | 1.0000 / 1.0000 (622.0) | 1.0000 / 0.6667 (459.9) |
| Sealed `100x` (`213` events) | **1.0000** / **1.0000** (675.2) | **0.6667** / **0.8000** (658.7) | 1.0000 / 1.0000 (689.5) | 1.0000 / 1.0000 (686.2) | **0.1333** / **0.0667** (666.7) |
| Dev `10x` (seeds `100..104`) | 1.0000 / 1.0000 (677.0) | 0.9333 / 1.0000 (676.0) | 1.0000 / 1.0000 (524.3) | 1.0000 / 1.0000 (584.8) | 1.0000 / 0.6667 (438.7) |

- **S1 Compression Curve (`100x` noise, `full_history_tokens = 6,968`)**: `@120`: hit `0` (`67` tok, `23` elided); `@220`: hit `0` (`161` tok, `22` elided); `@400`: **hit `1`** (`397` tok, `5.70%` of full history, `21` elided); `@700`: **hit `1`** (`653` tok, `9.37%` of full history, `19` elided); `@1200`: **hit `1`** (`1,165` tok, `16.72%`, `12` elided).
- **Governance & Cryptographic Erasure (`0x/10x/100x` Oracle Sealed)**: Revision acc `1.0000`, stale rate `0.0000`, conflict recall `1.0000`, silent persistence `0.0000`, `S6` access leakage `0.0000`, deletion verifier pass rate `1.0000` (`max_residual_hits = 0`), audit hash chain & who/what/why rate `1.0000`.

### 4.2 Phase 2 Automated Extractor Cliff (`10x` Noise, Sealed `[200..204]`, Budget = 700)

| Ingestion Mode | `eRST` Bundle / Dec (Tok) | `B1` Bundle / Dec | `B2` Bundle / Dec | `B3` Bundle / Dec | Revision Acc / Stale Rate | Conflict Recall / Silent Persist | `S6` Leakage / Stub Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `oracle` | **1.0000** / **1.0000** (667.3) | 1.0000 / 1.0000 | 1.0000 / 0.6667 | 1.0000 / 1.0000 | 1.0000 / **0.0000** | 1.0000 / **0.0000** | **0.0000** / **1.0000** |
| `rules` | **0.3333** / **0.3333** (648.8) | 0.3333 / 0.3333 | 0.3333 / 0.3333 | 0.3333 / 0.3333 | 1.0000 / **1.0000** | **0.6667** / **0.3333** | **0.5000** / 0.0000 |
| `slm` (offline fallback) | **0.3333** / **0.3333** (648.8) | 0.3333 / 0.3333 | 0.3333 / 0.3333 | 0.3333 / 0.3333 | 1.0000 / **1.0000** | **0.6667** / **0.3333** | **0.5000** / 0.0000 |

`rules` only parses `S1` (`_COND_RE` matching `"unless potassium exceeds 5.5 mEq/L"`), missing `S2` authorization exceptions, `S4` `"due to"` discontinuations, `S3` supersession links, `S5` Furosemide slot normalization, and `S6` mental-health keyword sensitivity; `slm` falls back to `extract_rules` without local HF weights configured (`ingest/slm.py#L43-L67`).

---

## 5. Public-Memory Multi-Budget Matrices (`PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03`)

**Sources**: [Care Ledger comparative_summary.json](../careledger/evidence/public-memory/analysis/comparative_summary.json), [carememory comparative_summary.json](../carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json), [diagnostics.json](../careledger/evidence/public-memory/analysis/diagnostics.json).

![Public-memory budget sweep across LongMemEval-S, LoCoMo Cat 1-4, and MemoryAgentBench ruler_qa2_421K from 256 to 2048 nominal tokens.](assets/fig2_public_budget_sweep.png)

### 5.1 Overall Multi-Budget Matrix

| Benchmark & Unit (`n`) | Budget | `carememory v1` Rate (Tok / Ret / ms) | Care Ledger `governed` (Tok / Ret / ms) | Care Ledger `bm25` `k=12` (Tok / ms) | Care Ledger `vector` `k=12` (Tok / ms) |
|---|---:|---|---|---|---|
| **LongMemEval-S Answerable** (`n=470`, all gold sessions) | **256** | **0.6191** (241.0 / 2.53 / 71.0) | 0.5468 (233.1 / 1.85 / 458.2) | 0.5447 (222.5 / 174.3) | 0.4830 (222.7 / 14.0) |
| | **512** | **0.8170** (496.1 / 4.06 / 69.4) | 0.6745 (492.2 / 2.77 / 535.8) | 0.6723 (471.9 / 176.5) | 0.6340 (474.4 / 12.1) |
| | **1024** | **0.9064** (1008.9 / 7.26 / 70.3) | 0.7574 (1002.4 / 3.72 / 689.6) | 0.7553 (973.9 / 181.6) | 0.7128 (980.7 / 14.0) |
| | **2048** | **0.9532** (2031.2 / 12.48 / 70.9) | 0.8255 (2026.1 / 5.51 / 1050.5) | 0.8149 (1922.4 / 189.1) | 0.8213 (1937.0 / 16.1) |
| **LoCoMo Cat 1–4** (`n=1,533`, all gold turns) | **256** | 0.2394 (241.1 / 5.17 / 41.2) | **0.3203** (235.2 / 3.14 / 87.8) | **0.3203** (229.7 / 21.9) | 0.2224 (230.8 / 10.3) |
| | **512** | 0.3314 (496.6 / 10.56 / 41.0) | **0.3986** (492.3 / 6.53 / 126.3) | 0.3973 (485.7 / 22.2) | 0.3131 (486.4 / 10.6) |
| | **1024** | 0.4253 (1008.8 / 21.19 / 41.4) | **0.4547** (1004.7 / 13.20 / 196.8) | 0.4501 (912.3 / 22.8) | 0.3731 (846.1 / 12.0) |
| | **2048** | **0.5532** (2034.1 / 39.79 / 42.3) | 0.5232 (2026.8 / 26.40 / 325.8) | 0.4514 *(cap=12)* (921.1 / 25.2) | 0.3738 *(cap=12)* (850.7 / 12.8) |
| **MemoryAgentBench `ruler_qa1_197K`** (`n=100`, 1,204 chunks, answer string) | **256** | **0.71** (220.5 / — / 128.4) | 0.68 (213.2 / — / 743.1) | 0.68 (184.8 / 93.6) | 0.66 (203.4 / 16.4) |
| | **512** | 0.83 (483.0 / — / 139.8) | **0.84** (477.8 / — / 820.8) | 0.83 (452.1 / 85.6) | 0.77 (464.7 / 17.9) |
| | **1024** | 0.90 (989.2 / — / 128.0) | **0.93** (987.5 / — / 310.6) | 0.92 (967.7 / 114.5) | 0.87 (965.8 / 18.2) |
| | **2048** | **0.96** (2012.7 / — / 130.0) | **0.96** (2006.2 / — / 434.9) | 0.95 (1968.7 / 253.8) | 0.93 (1959.3 / 22.3) |
| **MemoryAgentBench `ruler_qa2_421K`** (`n=100`, 3,307 chunks, answer string) | **256** | **0.49** (234.5 / 2.80 / 289.4) | 0.41 (230.9 / — / 1675.3) | 0.41 (— / 205.9) | 0.42 (— / 39.7) |
| | **512** | **0.61** (489.9 / 5.35 / 291.6) | 0.56 (487.8 / — / 690.1) | 0.56 (— / 364.5) | 0.56 (— / 41.7) |
| | **1024** | **0.72** (1002.6 / 10.01 / 307.5) | 0.62 (995.9 / — / 1239.9) | 0.62 (— / 392.0) | 0.63 (— / 44.8) |
| | **2048** | **0.81** (2022.2 / 19.49 / 289.8) | 0.73 (2026.7 / — / 1186.7) | 0.71 (— / 308.0) | 0.72 (— / 43.0) |

### 5.2 Category & Answer-Type Splits (`PB-LME-02`, `PB-LCM-02`, `PB-MAB-03`, Unanswerable `_abs`/Cat 5)

**LongMemEval-S Answerable Subsets (`n = 470`)**:

| Category (`n`) | `@512` `governed` / `vector` / **`carememory`** | `@2048` `governed` / `bm25` / `vector` / **`carememory`** |
|---|---:|---:|
| `knowledge-update` (`72`) | 0.7917 / 0.6528 / **0.8750** | 0.9861 / 0.9722 / 0.9722 / **1.0000** |
| `multi-session` (`121`) | 0.3884 / 0.4050 / **0.6446** | 0.6529 / 0.6281 / 0.6942 / **0.9256** |
| `single-session-assistant` (`56`) | 0.9643 / 1.0000 / **1.0000** | 1.0000 / 1.0000 / 1.0000 / **1.0000** |
| `single-session-preference` (`30`) | 0.5000 / 0.9000 / **0.9667** | 0.8333 / 0.8000 / 0.9000 / **0.9667** |
| `single-session-user` (`64`) | 0.9688 / 0.9062 / **1.0000** | 1.0000 / 1.0000 / 0.9531 / **1.0000** |
| `temporal-reasoning` (`127`) | 0.6457 / 0.4803 / **0.7402** | 0.7323 / 0.7323 / 0.6929 / **0.9055** |

**LoCoMo Categories 1–4 (`n = 1,533`)**:
- `@512`: `Cat 1 (280)` Care Ledger `0.0393` vs `carememory` `0.0286`; `Cat 2 (320)` `0.4969` vs `0.3656`; `Cat 3 (92)` `0.1087` vs **`0.1304`**; `Cat 4 (841)` `0.5125` vs `0.4411`.
- `@2048`: `Cat 1` **`0.1357`** vs `0.0857`; `Cat 2` `0.6094` vs `0.6250`; `Cat 3` **`0.3043`** vs `0.2609`; `Cat 4` **`0.6980`** vs `0.6587`.
- Cluster-bootstrap 95% CI on `carememory`: `[0.2154, 0.2666]` (`256`), `[0.2948, 0.3770]` (`512`), `[0.3858, 0.4718]` (`1024`), `[0.5108, 0.5954]` (`2048`).

**MemoryAgentBench `ruler_qa2_421K` Binary vs Entity Split (`n = 100`)**:

| Answer Type (`n`) | `@256` `gov` / **`cm`** | `@512` `gov` / **`cm`** | `@1024` `gov` / **`cm`** | `@2048` `gov` / **`cm`** |
|---|---:|---:|---:|---:|
| `binary_yes_no` (`12`) | 0.0000 / 0.0000 | 0.0000 / 0.0000 | 0.0833 / 0.0000 | **0.2500** / 0.0833 |
| `non_binary_entity` (`88`) | 0.4659 / **0.5568** | 0.6364 / **0.6932** | 0.6932 / **0.8182** | 0.7955 / **0.9091** |

**Unanswerable Abstention Probes (`PB-LME-02 _abs`, `n=30` & `PB-LCM-03 Cat 5`, `n=446`)**:
- Empty packets produced across all methods (`governed`, `bm25`, `vector`, `carememory`) and all four budgets (`256..2048`): **`0 / 30` (`0.0000`)** on LongMemEval `_abs` and **`0 / 446` (`0.0000`)** on LoCoMo Cat 5 (`mean_returned` on `_abs` ranged `1.73–6.47` items in Care Ledger vs `2.87–13.77` in `carememory`; on Cat 5, `3.06–26.29` in Care Ledger vs `5.16–40.12` in `carememory`).
- End-to-end LLM refusal rate with an answer generator: **not measured**.

---

## 6. Diagnostic Causes, Pinned Dataset Checksums & Protocol Caveats

| Artifact / Asset | Pinned Source & SHA-256 Digest | Corpus Size & Protocol Constraints |
|---|---|---|
| `longmemeval_s_cleaned.json` | [`xiaowu0162/longmemeval-cleaned`](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned)<br>`d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` | 500 dialogues, 23,867 sessions, 246,750 turns (`192,169` unique texts); 22 queries truncated (`>200` chars). |
| `locomo10.json` | [`snap-research/locomo`](https://github.com/snap-research/locomo)<br>`79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` | 10 conversations, 272 sessions, 5,882 turns (`1,533` Cat 1–4 + `446` Cat 5; 7 items skipped for missing/unresolvable gold refs). |
| `accurate.parquet` | [`ai-hyz/MemoryAgentBench`](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench)<br>`56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1` | 22 parquet rows total; only rows 0–1 (`ruler_qa1_197K`: 1,204 chunks; `ruler_qa2_421K`: 3,307 chunks) split cleanly on `Document \d+:`; rows 2–21 (`1,800` QA) lack chunk boundaries and were excluded. |
| `all-MiniLM-L6-v2` (ONNX) | Local model (`RTX 3050 6GB`, `onnxruntime 1.21.0`)<br>`913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3` | **Protocol asymmetry**: Care Ledger GPU encoded with `max_input_tokens=256`, `top_k=12` for `bm25`/`vector`, uncapped for `governed`; `carememory v1` used `max_length=128` (`k=40` FTS5 + cosine RRF). |
| `sealed_freeze.json` (`carememory`) | [sealed_freeze.json](../carememory/results/sealed_freeze.json)<br>`5e8e6fe23318d1627756434c9bccb620cacf96d4d923d4732be91264c8b8f283` | 36 frozen source/config/test files verified post-run (`verified=True`). |
