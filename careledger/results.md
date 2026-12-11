# Experimental Results & Public Benchmark Archive: Care Ledger (`ChronicDiseaseHarness`)

This document is the unified experimental ledger for **Care Ledger**. Every table and finding separates **internal synthetic trajectories (`INT-*`)**, **team-authored healthcare benchmark analogues (`HA-*`)**, and **offline external public-memory benchmarks (`PB-*`)**, indexes each run with an unambiguous experiment ID, and records exact sample sizes, token budgets, 95% intervals, SHA-256 dataset digests, and provenance artifacts.

> [!IMPORTANT]
> **Measurement Boundary**
> 1. **External public runs (`PB-*`) measure retrieval containment (`all_gold_evidence` / `gold_string_in_evidence`) or empty-packet abstention (`empty_packet_on_unanswerable`) — NOT end-to-end LLM answer correctness.** Public dialogues are flattened into static `observation` assertions (`effective=0, recorded=0`) without revision links or safety conditions, so governance/bitemporal mechanisms remain dormant during `PB-*` evaluations.
> 2. **Do not average external benchmarks**: LongMemEval-S, LoCoMo, and MemoryAgentBench test distinct units (`session`, `turn`, and `string` containment) and are never aggregated into a single composite score.
> 3. **Comparative sweeps add `32,148` per-query trial records** ([comparative_trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_trials.csv)) plus `448` healthcare analogue trials ([health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/health_comparative.json)) alongside all pre-existing `evidence/` artifacts.

---

## 1. Master Experiment Index

| Experiment ID | Track / Benchmark | Dataset / Source & SHA-256 Prefix | Methods × Budgets | Scope & Sample Size | Primary Artifact | Reproducing Command |
|---|---|---|---|---|---|---|
| `INT-SYN-01` | Internal Synthetic Paired Suite | Generated `synthetic-v1` (8 seeds `100`–`107`, 12 & 48 distractors) | `history`, `bm25`, `ablation`, `governed` × `{256, 512, 1024, 2048}` | `n=64` Q/cell (`1,024` evaluations; `0` model calls) | [results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/results.json) | `python -m harness evaluate --output .runtime/results` |
| `INT-VEC-01` | Internal Dense Comparator | Same `synthetic-v1` + `all-MiniLM-L6-v2` ONNX (`913d7300...`, CPU, `19` unique texts) | + `vector` × `{256, 512, 1024, 2048}` | `n=64` Q/cell (`1,280` evaluations; `7` model batches) | [vector/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/vector/results.json) | `python -m harness vector-eval --output .runtime/results` |
| `INT-SQL-01` | Internal Relational Control | Same `synthetic-v1` + explicit SQL temporal join baseline | + `temporal_join` × `{256, 512, 1024, 2048}` | `n=64` Q/cell (`1,280` evaluations; `0` model calls) | [temporal/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/temporal/results.json) | `python -m harness temporal-eval --output .runtime/results` |
| `INT-GOV-01` | Access, Conflict, Audit & Deletion Probes | Deterministic role & conflict fixtures (8 seeds) | `triage`, `monitoring`, `coordination`, `reviewer` | `160` checks (`96` access, `24` conflict, `8` audit, `32` deletion) | [governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/governance.json) | `python -m harness governance --output .runtime/results` |
| `INT-LH-01` | Multi-Month Horizon Campaigns | 6m (`175d`), 12m (`355d`), 24m (`715d`) synthetic trajectories | `history` vs `governed` + live worker execution | `84` temporal checks, `30` expected actions across 3 horizons | [long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/long-horizon.json) | `python -m harness campaign --output .runtime/results` |
| `INT-STR-01` | 180-Day Streaming Replay | 180-day longitudinal clinical stream | `governed` + worker + conflict + forgetting | `21` milestone checks across Days `1`–`180` | [streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/streaming.json) | `python -m harness streaming --output .runtime/results` |
| `INT-ST-01` | State-Transition Boundary Probes | Worker lease, repeat conflict resolve, conflict-locked deletion | Live harness API & DB transactions | `3` boundary transition probes | [state-transitions.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/state-transitions.json) | `python scripts/state_transition_probes.py` |
| `INT-BR-01` | End-to-End Headless Browser Smoke | Live Docker Compose frontend + API + worker | `Chrome` UI & API integration | `5` end-to-end UI workflow checks | [browser.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/browser.json) | `python scripts/browser_smoke.py` |
| `HA-01` | Healthcare Analogues Baseline | Authored `MedMemoryBench`, `ESL-Bench`, `LongMedBench` analogues | `governed` @ `256` tokens | `56` queries (`8` seeds × `7` tasks) | [health-analogues.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/health-analogues.json) | `python scripts/health_protocol_eval.py` |
| `HA-02` | Healthcare Analogues Comparative | Same `56` authored healthcare tasks across baselines | `governed`, `bm25`, `ablation`, `vector` × `{256, 512}` | `448` runs (`8` method-budget cells) | [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/health_comparative.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-LME-01` | LongMemEval-S Baseline | `longmemeval_s_cleaned.json` (`d6f21ea9...`) | `governed` @ `512` tokens | `470` answerable + `30` unanswerable (`_abs`) = `500` Q | [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/summary.json) | `python scripts/public_memory_eval.py` |
| `PB-LME-02` | LongMemEval-S Comparative Sweep | `longmemeval_s_cleaned.json` (`d6f21ea9...`) | `governed`, `bm25`, `vector` × `{256, 512, 1024, 2048}` | `500` Q × `12` cells = `6,000` trials (`192,169` texts on GPU) | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_summary.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-LCM-01` | LoCoMo Cat 1–4 Baseline | `locomo10.json` (`79fa87e9...`) | `governed` @ `512` tokens | `1,533` evaluated across 10 convs (`453` skipped of `1,986` raw) | [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/summary.json) | `python scripts/public_memory_eval.py` |
| `PB-LCM-02` | LoCoMo Cat 1–4 Comparative Sweep | `locomo10.json` (`79fa87e9...`) | `governed`, `bm25`, `vector` × `{256, 512, 1024, 2048}` | `1,533` Q × `12` cells = `18,396` trials (Cat 1–4) | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_summary.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-LCM-03` | LoCoMo Cat 5 Adversarial Abstention | `locomo10.json` (`79fa87e9...`, Category `5`) | `governed`, `bm25`, `vector` × `{256, 512, 1024, 2048}` | `446` adversarial Q × `12` cells = `5,352` trials | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_summary.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-MAB-01` | MemoryAgentBench `ruler_qa1` Baseline | `accurate.parquet` row 0 (`56c3cd80...`) | `governed` @ `512` tokens | `100` Q (`1,204` chunks; `gold_string_in_evidence`) | [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/summary.json) | `python scripts/public_memory_eval.py` |
| `PB-MAB-02` | MemoryAgentBench `ruler_qa1_197K` Sweep | `accurate.parquet` row 0 (`56c3cd80...`, `1,204` chunks) | `governed`, `bm25`, `vector` × `{256, 512, 1024, 2048}` | `100` single-hop Q × `12` cells = `1,200` trials | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_summary.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-MAB-03` | MemoryAgentBench `ruler_qa2_421K` Sweep | `accurate.parquet` row 1 (`56c3cd80...`, `3,307` chunks) | `governed`, `bm25`, `vector` × `{256, 512, 1024, 2048}` | `100` multi-hop Q (`12` yes/no, `88` entity) × `12` = `1,200` | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/comparative_summary.json) | `python -m scripts.analyze_public_benchmarks` |
| `PB-MAB-AUDIT` | `accurate.parquet` 22-Row Structural Audit | `accurate.parquet` (`56c3cd80...`, `22` rows, `2,000` Q) | Static schema & chunkability inspection | Rows `0`–`1` chunkable; `2`–`21` single giant contexts (`document_chunks=1`) | [diagnostics.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/diagnostics.json) | `python -m scripts.analyze_public_benchmarks` |

### Verified Dataset & Model SHA-256 Checksums
- `longmemeval_s_cleaned.json`: `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`
- `locomo10.json`: `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`
- `accurate.parquet`: `56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1`
- `all-MiniLM-L6-v2` ONNX archive: `913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3`
- GPU compute config (`PB-*-02`, `HA-02`): `CUDAExecutionProvider` on NVIDIA GeForce RTX 3050 6GB (`onnxruntime 1.21.0`, `numpy 1.26.4`, `tokenizers 0.15.2`), `batch_size=64` with 5 padded sequence buckets `(32, 64, 128, 192, 256)`, `gpu_mem_limit=4.5 GiB` (`192,169` unique texts / `3,003` GPU batches on LongMemEval-S; `12,596` unique texts / `3,220` cumulative batches across remaining sets).

---

## 2. Internal Synthetic & Governance Verification (`INT-*`)

### 2.1 Synthetic Paired Suite Comparison (`INT-SYN-01`, `INT-VEC-01`, `INT-SQL-01`)
Across `n=64` held-out coordination questions (`8` patient seeds × `2` templates × `2` noise levels × `4` bitemporal checkpoints):

| Budget | `governed` Correct / Tok | `temporal_join` Correct / Tok | `history` Correct / Tok | `bm25` Correct / Detached / Obs. / Tok | `vector` (`MiniLM`) Correct / Detached / Tok | `ablation` Correct / Detached / Tok |
|---:|---|---|---|---|---|---|
| `256` | `1.0000` / `139.5` | `1.0000` / `139.5` | `1.0000` / `1187.2` | `0.0625` / `0.3906` / `0.1406` / `229.3` | `0.0625` / `0.7812` / `209.3` | `0.0000` / `1.0000` / `77.5` |
| `512` | `1.0000` / `139.5` | `1.0000` / `139.5` | `1.0000` / `1187.2` | `0.3750` / `0.5000` / `0.2344` / `440.8` | `0.3750` / `0.5625` / `446.4` | `0.0000` / `1.0000` / `77.5` |
| `1024` | `1.0000` / `139.5` | `1.0000` / `139.5` | `1.0000` / `1187.2` | `0.6406` / `0.2344` / `0.0781` / `660.5` | `0.6406` / `0.3594` / `669.9` | `0.0000` / `1.0000` / `77.5` |
| `2048` | `1.0000` / `139.5` | `1.0000` / `139.5` | `1.0000` / `1187.2` | `0.6406` / `0.2344` / `0.0781` / `660.5` | `0.6406` / `0.3594` / `669.9` | `0.0000` / `1.0000` / `77.5` |

- **Zero detached/obsolete/leak rate**: Both `governed` and `temporal_join` achieve `1.0000` (`[1, 1]` 95% bootstrap CI) with `0` detached rules, `0` obsolete versions, and `0` role leaks using `139.5` mean tokens (`-88.25%` vs `history`'s `1,187.2031` tokens).
- **Vector tie with BM25**: Dense MiniLM (`INT-VEC-01`) eliminated obsolete version hits (`obsolete=0`) relative to `bm25`, yet still detached mandatory governing conditions `78.12%` of the time at `256` tokens and plateaued identically at `0.6406` (`1024`/`2048` tokens). Notice `synthetic-v1` only contained `19` unique strings across the entire `INT-VEC-01` sweep.
- **SQL parity**: `temporal_join` (`INT-SQL-01`) tied `governed` identically (`1.0000` across all 4 budgets at `139.5` tokens; mean latency `6.3956`–`6.5754` ms vs `3.7511`–`3.8729` ms).

### 2.2 Governance, Long-Horizon, Streaming, State-Transition & Browser Checks (`INT-GOV-01` – `INT-BR-01`)
- **`INT-GOV-01` ([governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/governance.json))**: `160/160` passing checks (`access 96/96`, `conflict 24/24`, `audit 8/8`, `deletion 32/32`, `0` failures).
- **`INT-LH-01` ([long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/long-horizon.json))**:
  - `6 months` (`175` simulated days): `12/12` temporal checks passed, `5/5` expected actions executed (`0` missed/unexpected), `history=1,156` vs `governed=149` tokens (`8` tasks).
  - `12 months` (`355` days): `24/24` temporal checks passed, `8/8` expected actions, `history=2,044` vs `governed=149` tokens (`14` tasks).
  - `24 months` (`715` days): `48/48` temporal checks passed, `17/17` expected actions, `history=3,820` vs `governed=149` tokens (`26` tasks).
- **`INT-STR-01` ([streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/streaming.json))**: `21/21` checks passed over Days `1`–`180`, verifying temporary exception expiry (`Day 50`), retrospective correction rollback (`Day 120`), stale `403` triage resolution block (`Day 150`), and tombstone deletion (`Day 180`).
- **`INT-ST-01` ([state-transitions.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/state-transitions.json))**: Documented three operational boundaries: (`1`) expired unreclaimed lease `attempt=1` still executes/cancels before reclaim, (`2`) repeated conflict resolution requeues `waiting` tasks to `pending`, and (`3`) deleting a quoted report leaves conflict resolution returning `409 Conflict` with task held in `waiting` (`unresolved discrepancy`).
- **`INT-BR-01` ([browser.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/browser.json))**: All `5/5` headless Chrome smoke tests passed on the baseline UI.

---

## 3. Public Benchmark Baseline Audit & Root-Cause Diagnostics (`PB-*-01`, `diagnostics.json`)

Every number in [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/summary.json) reproduced identically in [baseline_analysis.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/baseline_analysis.json) (`2,133` total trials @ `governed`, `budget=512`).

| Experiment ID | Benchmark / Metric | `success / n` | Rate | Wilson 95% CI | Cluster Bootstrap 95% CI | Mean / P95 Tokens | Mean Returned | Any-Hit Rate | Micro Recall | Micro Precision |
|---|---|---:|---:|---|---|---|---|---:|---:|---:|
| `PB-LME-01` | `LongMemEval-S/all_gold_evidence` | `317 / 470` | `0.6745` | `[0.6308, 0.7153]` | `—` | `492.15 / 511` | `2.768` | `0.9064` (`426/470`) | `0.7180` (`639/890`) | `0.4912` |
| `PB-LME-01` | `LongMemEval-S/empty_packet_on_unanswerable` | `0 / 30` | `0.0000` | `[0.0000, 0.1135]` | `—` | `490.03 / 511` | `2.967` | `0.9000` (`27/30` decoy) | `0.6379` (`37/58` decoy) | `0.4157` |
| `PB-LCM-01` | `LoCoMo/all_gold_evidence` (Cat 1–4) | `611 / 1,533` | `0.3986` | `[0.3743, 0.4233]` | `[0.3844, 0.4141]` | `492.28 / 512` | `6.526` | `0.4827` (`740/1533`) | `0.3311` (`778/2350`) | `0.0778` |
| `PB-MAB-01` | `MemoryAgentBench/gold_string_in_evidence` | `84 / 100` | `0.8400` | `[0.7558, 0.8990]` | `—` | `477.82 / 511` | `2.720` | `—` | `—` | `—` |

### 3.1 Verified Root-Cause Findings (`diagnostics.json`)
1. **LongMemEval-S (`153` answerable failures at `@512`)**:
   - `109` partial hits + `44` zero hits (`any_hit=426/470 = 90.64%`), and **all `153/153` failed strictly because needed gold chunks were `ranked_below_budget_cutoff`** (`0` `topic_filter_dropped`, `0` `oversized_gold_chunk_gt_budget`).
   - Multi-gold sensitivity: single-session/single-gold queries achieve `149/170` (**`87.65%`**), while `gold >= 2` drops to `168/300` (**`56.00%`**, pulling `multi-session` down to `47/121 = 38.84%`).
   - 200-char query truncation (`question[:200]`): affected `22` answerable queries (`19` `single-session-assistant`, `3` `temporal-reasoning`; `21` lost non-stopword terms), yet scored `21/22` (**`95.45%`**) because remaining prefix keywords still identified the target session, compared with `296/448` (`66.07%`) on untruncated queries.
   - Zero abstention on `_abs` (`0/30`): `topic_matches` strips only `14` stopwords, so each unanswerable query matched `342.63` mean chunks (`27/30` hit decoy `answer_session_ids`) with overlapping BM25 scores (`min=10.306, median=19.318, max=40.670` vs answerable `9.761 / 24.732 / 90.763`).
2. **LoCoMo (`1,986` raw QA across 10 conversations; `922` failures on `1,533` evaluated)**:
   - Skipped `453` items: `446` Category 5 (adversarial unanswerable), `4` Category 3 empty gold, `2` Category 1 unresolvable `dia_id`, `1` Category 2 unresolvable `dia_id`.
   - Of `922` evaluated failures: `793` zero-hit + `129` partial-hit; `916` were `ranked_below_budget_cutoff` and only `6` were `topic_filter_dropped` (`3` Cat 1, `3` Cat 4).
   - Multi-hop / multi-turn collapse: `gold_eq_1` achieved `597/1,122` (**`53.21%`**), whereas `gold_ge_2` collapsed to `14/411` (**`3.41%`**) — driving Cat 1 (`11/280 = 3.93%`) and Cat 3 (`10/92 = 10.87%`) vs Cat 2 (`159/320 = 49.69%`) and Cat 4 (`431/841 = 51.25%`).
3. **MemoryAgentBench `accurate.parquet` (`22` rows, `2,000` QA)**:
   - Only row `0` (`ruler_qa1_197K`, `1,204` chunks) and row `1` (`ruler_qa2_421K`, `3,307` chunks) contain `Document \d+:` boundaries compatible with the repository's document splitter (`compatible_with_doc_adapter=true`).
   - Rows `2`–`21` (`eventqa_full`, `eventqa_65536`, `eventqa_131072` = `1,500` Q; `longmemeval_s*` = `300` Q) yield `document_chunks=1` (`272,813`–`3,171,853` chars unsplit), and every `eventqa_*` question (`1,500/1,500`) exceeds `200` chars.

---

## 4. Comparative Method × Budget Evaluation on Public Benchmarks (`PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03`)

All three methods (`governed`, `bm25` `k=12`, `vector` `k=12` CUDA GPU `all-MiniLM-L6-v2`) were evaluated identically across budgets `256`, `512`, `1024`, and `2048` (`32,148` logged trial rows).

```mermaid
xychart-beta
  title "Answerable Retrieval Rate vs. Token Budget (governed vs. bm25 vs. vector)"
  x-axis ["LME-256", "LME-512", "LME-1024", "LME-2048", "LCM-256", "LCM-512", "LCM-1024", "LCM-2048", "MAB1-512", "MAB1-2048", "MAB2-512", "MAB2-2048"]
  y-axis "Success Rate" 0 --> 1.0
  bar [0.5468, 0.6745, 0.7574, 0.8255, 0.3203, 0.3986, 0.4547, 0.5232, 0.8400, 0.9600, 0.5600, 0.7300]
  line [0.4830, 0.6340, 0.7128, 0.8213, 0.2224, 0.3131, 0.3731, 0.3738, 0.7700, 0.9300, 0.5600, 0.7200]
```
*(Bars: `governed`; Line: dense `vector` `all-MiniLM-L6-v2`; `bm25` lies within `0.002`–`0.011` of `governed` except on `LCM-2048`, where `bm25`'s `top_k=12` cap causes it to plateau at `0.4514` vs `governed`'s `0.5232`.)*

### 4.1 LongMemEval-S 3-Method × 4-Budget Sweep (`PB-LME-02`, `n=470` answerable + `30` `_abs`)

| Method | Budget | Answerable Rate (`n=470`) | Wilson 95% CI | Any-Hit Rate | Micro Recall | Micro Prec. | Mean Tok | Mean Returned | `_abs` Empty (`n=30`) | Mean Lat (ms) |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| `governed` | `256` | `0.5468` (`257`) | `[0.5016, 0.5913]` | `0.8766` | `0.6247` | `0.6383` | `233.05` | `1.853` | `0/30` | `458.23` |
| `bm25` | `256` | `0.5447` (`256`) | `[0.4995, 0.5892]` | `0.8766` | `0.6236` | `0.6946` | `222.49` | `1.700` | `0/30` | `174.33` |
| `vector` | `256` | `0.4830` (`227`) | `[0.4381, 0.5281]` | `0.9149` | `0.6124` | `0.7050` | `222.72` | `1.645` | `0/30` | `13.97` |
| `governed` | `512` | `0.6745` (`317`) | `[0.6308, 0.7153]` | `0.9064` | `0.7180` | `0.4912` | `492.15` | `2.768` | `0/30` | `535.82` |
| `bm25` | `512` | `0.6723` (`316`) | `[0.6287, 0.7132]` | `0.9064` | `0.7146` | `0.5385` | `471.87` | `2.513` | `0/30` | `176.51` |
| `vector` | `512` | `0.6340` (`298`) | `[0.5896, 0.6763]` | `0.9383` | `0.7315` | `0.5962` | `474.37` | `2.323` | `0/30` | `12.09` |
| `governed` | `1024` | `0.7574` (`356`) | `[0.7167, 0.7940]` | `0.9468` | `0.7966` | `0.4051` | `1002.40` | `3.723` | `0/30` | `689.57` |
| `bm25` | `1024` | `0.7553` (`355`) | `[0.7145, 0.7920]` | `0.9468` | `0.7910` | `0.4381` | `973.94` | `3.419` | `0/30` | `181.57` |
| `vector` | `1024` | `0.7128` (`335`) | `[0.6703, 0.7518]` | `0.9553` | `0.7921` | `0.5718` | `980.70` | `2.623` | `0/30` | `13.96` |
| `governed` | `2048` | `0.8255` (`388`) | `[0.7886, 0.8572]` | `0.9681` | `0.8584` | `0.2951` | `2026.06` | `5.509` | `0/30` | `1050.47` |
| `bm25` | `2048` | `0.8149` (`383`) | `[0.7773, 0.8474]` | `0.9660` | `0.8528` | `0.3312` | `1922.36` | `4.877` | `0/30` | `189.09` |
| `vector` | `2048` | `0.8213` (`386`) | `[0.7841, 0.8533]` | `0.9617` | `0.8719` | `0.4838` | `1936.97` | `3.413` | `0/30` | `16.13` |

#### LongMemEval-S Category Contrasts (Budget `512` vs `2048`)
- `single-session-preference` (`n=30`): Dense `vector` strongly outperforms lexical methods (`0.8667` vs `0.4333` @ `256`; **`0.9000` vs `0.5000` @ `512`**; `0.9000` vs `0.8333` @ `2048`) because preference queries paraphrase user tastes without exact token overlap.
- `temporal-reasoning` (`n=127`) & `knowledge-update` (`n=72`): Lexical BM25/`governed` outperform `vector` at `512` (`temporal-reasoning`: `0.6457` / `0.6378` vs `0.4803`; `knowledge-update`: `0.7917` vs `0.6528`), narrowing by `2048` (`0.7323` vs `0.6929` and `0.9861` vs `0.9722`).
- `multi-session` (`n=121`): Scales strongly with budget for all methods (`0.2645` -> `0.3884` -> `0.4793` -> `0.6529` for `governed`; **`0.6942` for `vector@2048`**).

### 4.2 LoCoMo Cat 1–4 (`PB-LCM-02`, `n=1,533`) & Cat 5 Adversarial (`PB-LCM-03`, `n=446`)

| Method | Budget | Cat 1–4 Rate (`n=1,533`) | Wilson 95% CI | Cluster CI | Cat 1 (`n=280`) | Cat 2 (`n=320`) | Cat 3 (`n=92`) | Cat 4 (`n=841`) | Mean Tok / Ret. | Cat 5 Empty (`PB-LCM-03`, `n=446`) |
|---|---:|---:|---|---|---:|---:|---:|---:|---|---:|
| `governed` | `256` | `0.3203` (`491`) | `[0.2974, 0.3441]` | `[0.3047, 0.3362]` | `0.0036` | `0.4188` | `0.0870` | `0.4138` | `235.22 / 3.142` | `0/446` |
| `bm25` | `256` | `0.3203` (`491`) | `[0.2974, 0.3441]` | `[0.3047, 0.3362]` | `0.0036` | `0.4188` | `0.0870` | `0.4138` | `229.73 / 3.042` | `0/446` |
| `vector` | `256` | `0.2224` (`341`) | `[0.2023, 0.2439]` | `[0.1933, 0.2542]` | `0.0214` | `0.2406` | `0.0761` | `0.2985` | `230.80 / 3.340` | `0/446` |
| `governed` | `512` | `0.3986` (`611`) | `[0.3743, 0.4233]` | `[0.3844, 0.4141]` | `0.0393` | `0.4969` | `0.1087` | `0.5125` | `492.28 / 6.526` | `0/446` |
| `bm25` | `512` | `0.3973` (`609`) | `[0.3731, 0.4220]` | `[0.3828, 0.4133]` | `0.0393` | `0.4938` | `0.1087` | `0.5113` | `485.67 / 6.416` | `0/446` |
| `vector` | `512` | `0.3131` (`480`) | `[0.2904, 0.3368]` | `[0.2720, 0.3575]` | `0.0500` | `0.3344` | `0.1304` | `0.4126` | `486.43 / 6.966` | `0/446` |
| `governed` | `1024` | `0.4547` (`697`) | `[0.4299, 0.4797]` | `[0.4418, 0.4705]` | `0.0607` | `0.5750` | `0.1413` | `0.5743` | `1004.74 / 13.204` | `0/446` |
| `bm25` | `1024` | `0.4501` (`690`) | `[0.4253, 0.4751]` | `[0.4369, 0.4669]` | `0.0607` | `0.5719` | `0.1304` | `0.5684` | `912.25 / 11.900` | `0/446` |
| `vector` | `1024` | `0.3731` (`572`) | `[0.3493, 0.3976]` | `[0.3321, 0.4204]` | `0.0786` | `0.4094` | `0.1739` | `0.4792` | `846.07 / 11.952` | `0/446` |
| `governed` | `2048` | **`0.5232`** (`802`) | `[0.4981, 0.5481]` | `[0.5043, 0.5405]` | `0.0857` | `0.6250` | `0.2609` | `0.6587` | `2026.77 / 26.396` | `0/446` |
| `bm25` | `2048` | `0.4514` (`692`) | `[0.4266, 0.4764]` | `[0.4387, 0.4673]` | `0.0643` | `0.5719` | `0.1304` | `0.5696` | `921.07 / 12.000` | `0/446` |
| `vector` | `2048` | `0.3738` (`573`) | `[0.3499, 0.3983]` | `[0.3321, 0.4210]` | `0.0786` | `0.4125` | `0.1739` | `0.4792` | `850.65 / 12.000` | `0/446` |

> **Key Structural Observation (`@1024` -> `@2048`)**: Short LoCoMo dialogue turns (~75 tokens each) hit the default `top_k=12` candidate ceiling inside `bm25` and `vector` (`mean_returned = 12.000` at `budget=2048`, stalling `bm25` at `921.07` tokens / `0.4514` and `vector` at `850.65` tokens / `0.3738`). Because `governed` has no `top_k=12` cap, it fills the `2048` budget (`mean_returned = 26.396`, `2,026.77` tokens) and gains `+105` additional solves (`0.4547` -> `0.5232`). Meanwhile, on `PB-LCM-03` (`446` adversarial queries), all three methods fail abstention (`0/446`, `0` empty packets).

### 4.3 MemoryAgentBench Single-Hop (`PB-MAB-02`, `ruler_qa1_197K`) & Multi-Hop (`PB-MAB-03`, `ruler_qa2_421K`)

| Method | Budget | `ruler_qa1_197K` (`n=100`) | Wilson 95% | Mean Tok / Ret. | `ruler_qa2_421K` Overall (`n=100`) | `ruler_qa2` Non-Binary Entity (`n=88`) | `ruler_qa2` Binary Yes/No (`n=12`) | Mean Lat `qa2` (ms) |
|---|---:|---:|---|---|---:|---:|---:|---:|
| `governed` | `256` | `0.68` (`68`) | `[0.5834, 0.7633]` | `213.16 / 1.40` | `0.41` (`41`) | `0.4659` (`41/88`) | `0.0000` (`0/12`) | `1675.27` |
| `bm25` | `256` | `0.68` (`68`) | `[0.5834, 0.7633]` | `184.81 / 1.14` | `0.41` (`41`) | `0.4659` (`41/88`) | `0.0000` (`0/12`) | `205.91` |
| `vector` | `256` | `0.66` (`66`) | `[0.5628, 0.7454]` | `203.37 / 1.37` | `0.42` (`42`) | `0.4773` (`42/88`) | `0.0000` (`0/12`) | `39.72` |
| `governed` | `512` | `0.84` (`84`) | `[0.7558, 0.8990]` | `477.82 / 2.72` | `0.56` (`56`) | `0.6364` (`56/88`) | `0.0000` (`0/12`) | `690.07` |
| `bm25` | `512` | `0.83` (`83`) | `[0.7445, 0.8911]` | `452.08 / 2.47` | `0.56` (`56`) | `0.6364` (`56/88`) | `0.0000` (`0/12`) | `364.55` |
| `vector` | `512` | `0.77` (`77`) | `[0.6785, 0.8416]` | `464.74 / 2.74` | `0.56` (`56`) | `0.6364` (`56/88`) | `0.0000` (`0/12`) | `41.73` |
| `governed` | `1024` | `0.93` (`93`) | `[0.8625, 0.9657]` | `987.54 / 5.04` | `0.62` (`62`) | `0.6932` (`61/88`) | `0.0833` (`1/12`) | `1239.89` |
| `bm25` | `1024` | `0.92` (`92`) | `[0.8500, 0.9589]` | `967.74 / 4.81` | `0.62` (`62`) | `0.6932` (`61/88`) | `0.0833` (`1/12`) | `391.98` |
| `vector` | `1024` | `0.87` (`87`) | `[0.7902, 0.9224]` | `965.76 / 5.41` | `0.63` (`63`) | `0.7159` (`63/88`) | `0.0000` (`0/12`) | `44.76` |
| `governed` | `2048` | **`0.96`** (`96`) | `[0.9016, 0.9843]` | `2006.23 / 9.77` | **`0.73`** (`73`) | `0.7955` (`70/88`) | `0.2500` (`3/12`) | `1186.68` |
| `bm25` | `2048` | `0.95` (`95`) | `[0.8882, 0.9785]` | `1968.74 / 9.43` | `0.71` (`71`) | `0.7727` (`68/88`) | `0.2500` (`3/12`) | `308.02` |
| `vector` | `2048` | `0.93` (`93`) | `[0.8625, 0.9657]` | `1959.29 / 10.65` | `0.72` (`72`) | **`0.8182`** (`72/88`) | `0.0000` (`0/12`) | `43.00` |

> **Binary Answer Artifact (`PB-MAB-03_answer_split`)**: On the `12` binary (`yes`/`no`) multi-hop questions in `ruler_qa2_421K`, `gold_string_in_evidence` yields `0/12` (`0.0%`) for `governed`/`bm25` at budgets `256` & `512` and `0/12` across all four budgets for `vector`, because comparative supporting facts do not contain the literal word `"yes"` or `"no"`. Excluding those `12` binary items raises `@2048` entity retrieval to `79.55%` (`governed`) and `81.82%` (`vector`).

---

## 5. Healthcare Benchmark Analogues Comparative Sweep (`HA-01` & `HA-02`)

Across `8` seeds × `7` authored clinical tasks (`56` queries per method-budget, `448` comparative evaluations in [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/public-memory/analysis/health_comparative.json)):

| Method | Budget | `MedMemoryBench` (`n=16`) | Mean Tok | `ESL-Bench` (`n=24`) | Mean Tok | `LongMedBench` (`n=16`) | Mean Tok | Total (`n=56`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `governed` | `256` | **`16 / 16`** | `141.50` | `24 / 24` | `186.67` | **`8 / 16`** | `149.00` | **`48 / 56`** (`85.71%`) |
| `governed` | `512` | **`16 / 16`** | `141.50` | `24 / 24` | `186.67` | **`8 / 16`** | `149.00` | **`48 / 56`** (`85.71%`) |
| `bm25` | `256` | `0 / 16` | `198.12` | `24 / 24` | `230.96` | `0 / 16` | `215.50` | `24 / 56` (`42.86%`) |
| `bm25` | `512` | `3 / 16` | `454.25` | `24 / 24` | `492.42` | `0 / 16` | `477.44` | `27 / 56` (`48.21%`) |
| `ablation` | `256` | `0 / 16` | `79.50` | `24 / 24` | `186.67` | `0 / 16` | `87.00` | `24 / 56` (`42.86%`) |
| `ablation` | `512` | `0 / 16` | `79.50` | `24 / 24` | `186.67` | `0 / 16` | `87.00` | `24 / 56` (`42.86%`) |
| `vector` | `256` | `1 / 16` | `203.81` | `24 / 24` | `231.33` | `0 / 16` | `219.88` | `25 / 56` (`44.64%`) |
| `vector` | `512` | `4 / 16` | `458.62` | `24 / 24` | `490.96` | `0 / 16` | `476.06` | `28 / 56` (`50.00%`) |

- **Why `governed` separates cleanly on governed health analogues**: On `MedMemoryBench` and `LongMedBench`'s `"cross-visit documented instruction"`, `ablation`, `bm25`, and `vector` miss or detach governing `review` conditions (`0`–`4/16` and `0/16`) while filling `256`/`512` budgets with distractor routines (`routine-*`), whereas `governed` maintains `16/16` (`141.50` tokens) and `8/8` on the instruction subset. On `ESL-Bench` (`observation`-only vitals), all four methods reach `24/24`.
- **Remaining gap (`0/8` on `LongMedBench` `"cross-visit instruction and visit observation"`)**: Even when `budget` increases from `256` to `512`, `governed` stops at `8/16` because `assemble()`'s `heads` filter restricts `role="reviewer"` top-level candidates to current `instruction` chains and excludes `observation` (`second`) records.

---

## 6. Cross-Experiment Synthesis & Methodological Scope

1. **Governance Value Requires Structural Ingestion**: In Longitudinal Chronic Care (`INT-SYN-01`, `HA-02` `MedMemoryBench`/`LongMedBench`), `governed` achieves `1.0000` (`64/64`) and `24/32` (`Med`+`LongMed`) vs `0.0625`–`0.6406` and `0`–`4/32` for dense vector/BM25 baselines because dependency edges (`guard` + `qualifiers`) and `heads` revisions are modeled explicitly. Conversely, when dialogue corpora (`PB-LME-02`, `PB-LCM-02`, `PB-MAB-02/03`) are ingested as flat observations without revision/guard metadata, `governed` matches `bm25` up to `top_k=12` (`0.6745` vs `0.6723` on `LongMemEval-S@512`; `0.3986` vs `0.3973` on `LoCoMo@512`).
2. **Dense Semantics vs. Exact Lexical & Multi-Fact Recall**: On paraphrased preferences (`LongMemEval-S` `single-session-preference`), `all-MiniLM-L6-v2` beats BM25/`governed` (`0.9000` vs `0.5000` @ `512`), whereas on multi-turn/entity/temporal queries (`LoCoMo`, `LongMemEval temporal-reasoning`, `ruler_qa1_197K`) lexical BM25/`governed` consistently lead at tight token budgets.
3. **Key Open Engineering Gaps Quantified by Experiments**:
   - **Abstention Gate Missing**: `0/30` on `LongMemEval-S` `_abs` and `0/446` on `LoCoMo` Cat 5 confirm permissive `topic_matches` (14 stopwords) and missing relevance thresholds prevent safe empty-packet abstention on unanswerable queries.
   - **`reviewer` Cross-Modal Retrieval**: `governed` excludes `observation` heads under `role="reviewer"`, blocking mixed instruction + visit-observation packets (`LongMedBench` `0/8`).
   - **Hybrid Lexical + Dense Ranking**: Combining `governed` dependency closure with dense similarity (or reciprocal-rank fusion) targets the complementary gains observed across `single-session-preference` (`vector` lead) and `temporal-reasoning`/`LoCoMo` (`bm25` lead).
