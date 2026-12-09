# Architectural Comparison: Original Care Ledger (`harness/`) vs. `carememory` (`eRST-GraphRAG`)

Both architectures were evaluated against the **exact same benchmark suites, seeds, query inputs (`question[:200]`), noise fixtures, and output schemas**. All original repository files (`harness/`, `frontend/`, `migrations/`, `scripts/`, `tests/`, `evidence/`, `docs/`) remain completely unmodified; `carememory` parity outputs live in matching schemas under [original_bench_parity/](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/).

---

## 1. Cross-Suite Headline Comparison

| Benchmark Suite | Scale / Samples | Original Care Ledger (`governed` / best) | `carememory` (`eRST-GraphRAG`) | Net Architectural Delta | Parity Artifact |
|---|---|---|---|---|---|
| **`PB-LME-02` LongMemEval-S** (answerable) | `470` Q × 4 budgets (`192,169` texts) | `0.5468` @ 256 / `0.6745` @ 512 / `0.7574` @ 1024 / `0.8255` @ 2048 | **`0.6191`** @ 256 / **`0.8170`** @ 512 / **`0.9064`** @ 1024 / **`0.9532`** @ 2048 | **`+7.2%` to `+14.9%`** across all 4 budgets (`+67` solves at `@512`) | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json) |
| **`PB-LME-02` LongMemEval-S (`_abs`)** | `30` unanswerable Q × 4 budgets | `0 / 30` (`0.0000`) | `0 / 30` (`0.0000`) | Parity gap — neither abstains on unanswerable noise | [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/summary.json) |
| **`PB-MAB-02` MemoryAgentBench `ruler_qa1_197K`** | `100` single-hop Q (`1,204` docs) | `0.68` @ 256 / `0.84` @ 512 / `0.93` @ 1024 / `0.96` @ 2048 | **`0.71`** @ 256 / `0.83` @ 512 / `0.90` @ 1024 / **`0.96`** @ 2048 | **`+0.03`** at `@256`, tie at `@2048` | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json) |
| **`PB-MAB-03` MemoryAgentBench `ruler_qa2_421K`** | `100` multi-hop Q (`3,307` docs) | `0.41` (`42` vec) / `0.56` / `0.62` (`63` vec) / `0.73` (`79.55%` entity) | **`0.49`** / **`0.61`** / **`0.72`** / **`0.81` (`90.91%` entity)** | **Outperforms all 3 original baselines across all 4 budgets (`+5` to `+10` pts)** | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json) |
| **`PB-LCM-02` LoCoMo (Cat 1–4)** | `1,533` Q across 10 convs × 4 budgets | `0.3203` / `0.3986` / `0.4547` / `0.5232` (`vector`: `0.2224`..`0.3738`) | `0.2394` / `0.3314` / `0.4253` / **`0.5532`** (`848/1,533`) | Trails lexical `bm25`/`governed` at `256`–`1024`, **leads `#1` at `@2048` (`+3.00%`)** | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json) |
| **`PB-LCM-03` LoCoMo (Cat 5 Adversarial)** | `446` unanswerable Q × 4 budgets | `0 / 446` (`0.0000`) | `0 / 446` (`0.0000`) | Parity gap — missing relevance floor / abstention gate | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json) |
| **`HA-01 / HA-02` Healthcare Analogues** | `56` clinical tasks (`8` seeds × `7` tasks) | `@256`: `48/56` (`85.71%`); `@512`: `48/56` (`85.71%`, `LongMedBench 8/16`) | `@256`: `32/56` (`57.14%`); `@512`: **`48/56` (`LongMedBench 16/16`)** | **Solves `LongMedBench` cross-modal observation `8/8` (`0/8` -> `8/8`)**, misses `temporal localization` (`0/8`) | [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json) |
| **`INT-SYN-01` (`synthetic-v1`)** | `n=64` Q/budget (`8` seeds × 2 noise × 4 bitemporal Q) | `1.0000` across `256..2048` (`139.5` tok, `0` leaks/detached/obsolete) | **`0.5000`** (`corrected=1.0`, `current=1.0`, `before=0.0`, `late=0.0`; `0` leaks/detached/obsolete); `true_at`/`believed_at` APIs **`1.0`** | **Bitemporal regression inside unified `assemble(t, x)`** due to in-place `valid_to`/`tx_to` close | [results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/results.json) |
| **`INT-GOV-01` Governance Probes** | `160` probes (`access/conflict/audit/delete`) | `160 / 160` (`0` failures) | `access 96/96`, `conflict 24/24`, `audit 8/8`, `deletion 24/32` (`8` historical-bitemp `t=1,x=1` misses) | Stronger crypto/hash-chain/STALE_BASIS primitives; `assemble(1,1)` bug + `mental_health` purpose-keyed consent nuance | [governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/governance.json) |
| **`INT-LH-01` Long-Horizon** | `6m`, `12m`, `24m` (`84` temporal checks) | `12/12`, `24/24`, `48/48` temporal; `149` tok vs `1,156..3,820` history + worker outbox | `assemble`: `4/12`, `4/24`, `4/48`; `believed_at`: **`12/12, 24/24, 48/48`**; `500` tok vs `685..2,521`; worker `N/A` | Separate `believed_at` passes `100%`; unified `assemble(t,x)` misses prior months; no worker daemon | [long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/long-horizon.json) |
| **`INT-STR-01` 180-Day Stream** | `11` longitudinal memory checks | `21/21` (with API/worker checks) | **`8 / 11`** memory checks passed (`budget=10` abstention, expiry, conflicts, deletion) | Exposes `-score/tokens` bundle penalty under 32 noise conditions at Day `120`/`180` | [streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/streaming.json) |

---

## 2. Detailed Public-Memory Comparisons (`question[:200]` Identical Inputs)

### 2.1 LongMemEval-S (`PB-LME-02`, `n=470` answerable + `30` `_abs`)

| Budget | Orig `governed` | Orig `bm25` | Orig `vector` | `carememory` (`eRST`) | `carememory` Any-Hit | `carememory` Micro Recall |
|---:|---:|---:|---:|---:|---:|---:|
| `256` | `0.5468` (`257`) | `0.5447` (`256`) | `0.4830` (`227`) | **`0.6191`** (`291`) | `0.9553` (`449`) | `0.7045` |
| `512` | `0.6745` (`317`) | `0.6723` (`316`) | `0.6340` (`298`) | **`0.8170`** (`384`) | `0.9851` (`463`) | `0.8573` |
| `1024` | `0.7574` (`356`) | `0.7553` (`355`) | `0.7128` (`335`) | **`0.9064`** (`426`) | `0.9872` (`464`) | `0.9326` |
| `2048` | `0.8255` (`388`) | `0.8149` (`383`) | `0.8213` (`386`) | **`0.9532`** (`448`) | **`0.9957`** (`468`) | **`0.9708`** |

**Category highlights (`@512` / `@2048`)**:
- `single-session-preference` (`n=30`): `carememory` reaches **`0.9667`** (`29/30`) at `@512` vs `governed` `0.5000` and `vector` `0.9000`.
- `multi-session` (`n=121`): `carememory` reaches **`0.6446`** @ `512` (`0.9256` @ `2048`) vs `governed` `0.3884` @ `512` (`0.6529` @ `2048`) and `vector` `0.6942` @ `2048`.
- `knowledge-update` (`n=72`): `carememory` hits **`1.0000` (`72/72`)** by `@1024` vs `governed` `0.9306` @ `1024` / `0.9861` @ `2048`.
- `temporal-reasoning` (`n=127`): `carememory` reaches **`0.7402`** @ `512` (`0.9055` @ `2048`) vs `governed` `0.6457` @ `512` (`0.7323` @ `2048`).

### 2.2 LoCoMo (`PB-LCM-02`, `n=1,533`) & MemoryAgentBench (`PB-MAB-02`, `PB-MAB-03`)

| Benchmark | Budget | Orig `governed` | Orig `bm25` | Orig `vector` | `carememory` |
|---|---:|---:|---:|---:|---:|
| **LoCoMo Cat 1–4** (`n=1,533`) | `256` | **`0.3203`** (`491`) | **`0.3203`** (`491`) | `0.2224` (`341`) | `0.2394` (`367`) |
| **LoCoMo Cat 1–4** (`n=1,533`) | `512` | **`0.3986`** (`611`) | `0.3973` (`609`) | `0.3131` (`480`) | `0.3314` (`508`) |
| **LoCoMo Cat 1–4** (`n=1,533`) | `1024` | **`0.4547`** (`697`) | `0.4501` (`690`) | `0.3731` (`572`) | `0.4253` (`652`) |
| **LoCoMo Cat 1–4** (`n=1,533`) | `2048` | `0.5232` (`802`) | `0.4514` (`692`) | `0.3738` (`573`) | **`0.5532`** (`848`) |
| **`MAB ruler_qa1_197K`** (`n=100`) | `256 / 512 / 1024 / 2048` | `0.68 / 0.84 / 0.93 / 0.96` | `0.68 / 0.83 / 0.92 / 0.95` | `0.66 / 0.77 / 0.87 / 0.93` | **`0.71`** / `0.83` / `0.90` / **`0.96`** |
| **`MAB ruler_qa2_421K`** (`n=100`) | `256 / 512 / 1024 / 2048` | `0.41 / 0.56 / 0.62 / 0.73` | `0.41 / 0.56 / 0.62 / 0.71` | `0.42 / 0.56 / 0.63 / 0.72` | **`0.49` / `0.61` / `0.72` / `0.81`** |
| **`MAB ruler_qa2` Non-Binary** (`n=88`) | `256 / 512 / 1024 / 2048` | `0.4659 / 0.6364 / 0.6932 / 0.7955` | `0.4659 / 0.6364 / 0.6932 / 0.7727` | `0.4773 / 0.6364 / 0.7159 / 0.8182` | **`0.5568 / 0.6932 / 0.8182 / 0.9091`** |

---

## 3. Healthcare Analogues (`HA-01 / HA-02`) & Synthetic Diagnostics (`INT-*`)

### 3.1 `HA-02` Task-by-Task Breakdown (`n=8` seeds per task)

| Reference & Task | Orig `governed@256` | Orig `governed@512` | `carememory@256` | `carememory@512` |
|---|---:|---:|---:|---:|
| `MedMemoryBench :: updated instruction` | `8 / 8` | `8 / 8` | **`8 / 8`** | **`8 / 8`** |
| `MedMemoryBench :: temporal localization` (`late` `x=posted-1`) | **`8 / 8`** | **`8 / 8`** | `0 / 8` | `0 / 8` |
| `ESL-Bench :: lookup before second measurement` | `8 / 8` | `8 / 8` | **`8 / 8`** | **`8 / 8`** |
| `ESL-Bench :: trend input pair` | `8 / 8` | `8 / 8` | **`8 / 8`** | **`8 / 8`** |
| `ESL-Bench :: explanation input pair` | `8 / 8` | `8 / 8` | `0 / 8` | **`8 / 8`** |
| `LongMedBench :: cross-visit documented instruction` | `8 / 8` | `8 / 8` | **`8 / 8`** | **`8 / 8`** |
| `LongMedBench :: cross-visit instruction & observation` | `0 / 8` | `0 / 8` | `0 / 8` | **`8 / 8`** |
| **Total (`n=56`)** | **`48 / 56`** | **`48 / 56`** | `32 / 56` | **`48 / 56`** |

Notice that `eRST_no_closure` dropped to `0 / 16` on `LongMedBench` and `0 / 16` on `MedMemoryBench` (`16 / 56` @ `256`, `24 / 56` @ `512`), isolating the causal necessity of hard-edge bundle closure in `carememory`. Similarly, on `INT-SYN-01`, `eRST_no_closure` suffered `0.4531` detached rate at `256` tokens (`0.0469` correct) vs `0.0000` detached rate under `eRST`.

---

## 4. Worthiness Assessment & Concrete Engineering Roadmap (`v2` Plan)

### What `carememory` (`eRST-GraphRAG`) Unquestionably Proves Worthy
1. **Substantially Stronger Longitudinal & Multi-Hop Retrieval (`+7.2%` to `+14.9%` on `LongMemEval-S`, `+8%`–`+10%` on `MAB ruler_qa2_421K`)**: Combining FTS5 BM25 + dense ONNX MiniLM via reciprocal-rank fusion without a fixed `top_k=12` cap solves paraphrased preferences (`96.67%` @ `512`), multi-session queries (`92.56%` @ `2048`), and 3,307-doc multi-hop entity synthesis (`90.91%` @ `2048`), and removes Care Ledger's `heads`-excludes-observations limitation on `LongMedBench` (`8/8` vs `0/8` @ `512`).
2. **Deeper Cryptographic & Semantic Governance Guarantees**: Per-CSU `AES-256-GCM` encryption + out-of-DB key shredding (`0` residual SQLite/FTS/vector plaintext), tamper-evident `GENESIS` SHA-256 audit chain + deterministic plain-English narrator, optimistic `STALE_BASIS` write guards, slot-collision checks, and explicit `GovernanceStub` / `ConditionWitness` markers represent clear architectural upgrades over plain SQLite rows in Care Ledger.

### Top 5 Highest-Impact Improvements Exposed by Original Parity Benchmarks
1. **Fix `valid_at(r, t, x)` Bitemporal Interval Checking in [closure.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/closure.py) (fixes `INT-SYN-01` `0.50 -> 1.00`, `HA-02` `48 -> 56/56`, `INT-LH-01` `4/48 -> 48/48`)**: Replace in-place `valid_to` / `tx_to` exclusion in `assemble(t, x)` with bitemporal version-slice visibility (or version rows keyed on `tx` slices using `initial_valid_to` when `x < tx_to`, and hindsight validity `t < valid_to` when queried before a superseding interval starts), bringing `assemble(t, x)` to `1.00` parity with `true_at` and `believed_at`.
2. **Remove Multi-Node Bundle Penalty `-b.score / b.tokens` in [assemble.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L309) (fixes `INT-STR-01` Day 120/180 under 32 distractors)**: Normalizing rank score by total rendered bundle tokens unfairly penalizes an `order` solely because it safely pulls `CONDITION_ON` constraints (~4× larger packet than a 1-node distractor). Score bundles by root relevance `max_member_score` (plus optional nuclearity weight) rather than `score / tokens`.
3. **Eliminate Unconditional Per-Query `_compute_full_history_tokens` Decryption (cuts `MAB qa2` query latency `290ms -> ~25ms`)**: Computing `full_history_tokens` on every `assemble()` call re-decrypts and regex-tokenizes the entire patient history (up to `3,307` rows per query). Make `full_history_tokens` optional (`include_full_history=False` by default, or incrementally cached per `(patient_id, max_seq)`), eliminating redundant AES-GCM sweeps on high-volume retrieval paths.
4. **Tighten Bundle Wire Format & Lexical Weight for Short Conversational Turns (`LoCoMo` `@256..@1024`, `HA-02 @256`)**: Compacting ISO-8601 header metadata inside `render_bundle_text()` (`~20` -> `~6` tokens per bundle) and increasing FTS5 weight vs dense MiniLM (or exact lexical match tie-break) recovers `LoCoMo` precision at tight `256`–`1024` budgets and fits `ESL-Bench` + `LongMedBench` bundles inside `256` tokens.
5. **Add Relevance-Floor Abstention Gate + Optional Role-Bound Consent (fixes `LME _abs 0/30` & `LoCoMo Cat 5 0/446`)**: Gate fallback `LIMIT 40` rows (`score=0.01`) behind a calibrated minimum BM25 + cosine relevance threshold so unanswerable queries return clean empty context instead of hallucination-inducing noise, and bind optional `consent.role_names` if patient consent should grant `mental_health` access to `clinician` independently of `decision_support`.
