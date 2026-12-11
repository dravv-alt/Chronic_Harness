# Evaluation Runs, Datasets & Architectural Inference Ledger (`evalruns.md`)

> [!IMPORTANT]
> **Purpose & Append-Only Rule**
> 1. This document is the single consolidated evaluation ledger for **both architectures** in this repository: **Approach A — Care Ledger** ([harness/](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/)) and **Approach B — `carememory` (`eRST-GraphRAG`)** ([carememory/](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/)).
> 2. **After every complete evaluation suite run**, append a clearly labeled new `RUN-*` section (using the Section 8 template) with exact commands, git/freeze SHA-256 checksums, raw metrics, delta against prior runs, causal inferences, and direct file proof links. Never overwrite historical runs.
> 3. **Measurement Boundary on External Public Benchmarks (`PB-*`)**: Public benchmarks ingest dialogue turns/documents as flat `observation` records (`effective=0, recorded=0`, 3,500-char non-overlap chunks, `question[:200]`) without an answer-generating LLM decoder. Scores measure **gold evidence containment** or **empty-packet abstention**, not end-to-end QA answer accuracy, and are **never averaged across benchmarks** (they measure session, turn, and substring units respectively).

---

## 1. Benchmark Suite & Dataset Catalog (Exact Parameters & Checksums)

Every run in Section 2–7 draws from the datasets and protocols defined below.

### 1.1 Internal Longitudinal & Governance Suites (`INT-*`)

| Suite ID | Generator / Fixture Script | Population / Scale | Temporal & Governance Mechanics Tested | Scoring & Tokenizer |
|---|---|---|---|---|
| `synthetic-v1` (`INT-SYN-01`, `INT-VEC-01`, `INT-SQL-01`) | [harness/scenario.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/scenario.py) & [harness/evaluate.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/evaluate.py) | `8` held-out seeds (`100..107`) × alternating `transport`/`handover` × `noise in {12, 48}` (`16` trajectories; `n=64` Q per method×budget). Dev tuning on seed `1` (`check-in`, `noise=12`, selecting `chosen_k=12` from `{3, 6, 12}`). | Late-arriving backdated instruction (`effective=change` in `31..38`, `posted=change + 2..6`), governing `review` condition (`blocked` on odd seeds), sensitive note (`private`, `cobalt marigold`), `quotation` conflict against `initial`, `4` query checkpoints: `before (change-1, 89)`, `late (change, posted-1)`, `corrected (change, posted)`, `current (89, 89)` × budgets `{256, 512, 1024, 2048}`. | Binary `correct` (expected head + `guard` present, conflicting peer absent, `0` forbidden leaks), `detached`, `obsolete`, `abstained`, `leaks`; regex token count `\w+\|[^\w\s]`; 1,000-resample patient bootstrap 95% CI (`seed=71`). |
| `INT-GOV-01` | [harness/governance_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/governance_eval.py) | `8` seeds (`0..7`), `check-in`, `noise=12` (`policy-{seed}`), `160` total assertions (`96` access, `24` conflict, `8` audit, `32` deletion). | Scoped role access (`monitoring`, `triage`, `coordination` / `decision_support`), absence of `cobalt marigold`, 403 blocks on audit & escalation/resolution, false-positive corroboration vs `STALE_BASIS`/disagreement opening, audit receipt verification, category delete (`sensitive`) + governing `review` delete (`[]` historical item vs `GovernanceStub`). | Exact match (`observed == expected`), fail-fast on discrepancy in Care Ledger; full trial log written to `governance.json`. |
| `INT-LH-01` | [harness/campaign.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/campaign.py) | `3` multi-month horizons: `6m` (`175d`), `12m` (`355d`), `24m` (`715d`). | Day-0 `recall` (`due=horizon*30-5`) + `old-handoff` superseded at `months//2`; monthly `rule-m` (`blocked` if `m % 5 == 1`) + `plan-m` (`start+3`) + `4` routine visits/mo + grant revocation (`m % 6 == 3`); `engine.dispose()` restart simulation + `worker.drain()` outbox execution. `12 / 24 / 48` bitemporal checks (`84` total) + `5 / 8 / 17` expected outbox actions (`30` total). | Care Ledger scores `temporal_failures`, `expected/unexpected/missed_actions`, `recall_verified`. `carememory` mirrors both `assemble(t,x)` and direct `believed_at()` checks (`worker` marked `N/A`). |
| `INT-STR-01` | [harness/streaming_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/streaming_eval.py) | `1` hand-authored 180-day longitudinal trajectory (`six-month-replay`). | Day `1` (`r1`+`condition`, triage block), Day `20` (report authorship, hypothetical query abstention), Day `30` (`r1b` + temporary `exception` expiring Day `50`), Day `45` (observation), Day `60` (`32` distractor `noise-0..31` + `budget=10` whole-bundle abstention), Day `85/90` retroactive correction (`r2`+`new-rule`), Day `100` stale checkpoint, Day `120` before/after belief, Day `150` stale `r1` quote + triage `403`, Day `180` exception delete + audit actor. | `21` checks in Care Ledger (incl. HTTP/worker/checkpoint/audit); `11` pure memory/policy/conflict parity checks in `carememory`. |
| `INT-ST-01` | [scripts/state_transition_probes.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/scripts/state_transition_probes.py) | `3` adversarial state-machine boundary cases. | (1) Expired unreclaimed lease (`attempt=1`), (2) Repeat `conflicts/quotation/resolve` requeuing `waiting` tasks to `pending`, (3) Deleting quoted report leaving resolve at `409 Conflict`. | Care Ledger API & DB boundary verification (`N/A` in `carememory`, which has no worker task queue). |
| `INT-BR-01` | [scripts/browser_smoke.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/scripts/browser_smoke.py) | `5` E2E browser checks against live Docker Compose stack. | Auth + revision rendering, historical query + receipt, live `BM25` vs `Governed` detachment panel, worker cancellation/waiting transition, triage preview secret redaction. | Headless Chrome DevTools DOM assertions. |

### 1.2 `carememory` Native Longitudinal Benchmark (`S1–S7`, `RUN-CM-NATIVE-*`)

- **Generators & Config**: [carememory/src/carememory/gen/scenarios.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/gen/scenarios.py), [noise.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/gen/noise.py), [build.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/gen/build.py), [generator.yaml](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/config/generator.yaml), [roles.yaml](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/config/roles.yaml).
- **Seed Split**: Disjoint `dev_seeds = [100, 101, 102, 103, 104]` (`n=5`) and `sealed_seeds = [200, 201, 202, 203, 204]` (`n=5`).
- **7 Clinical Scenarios per Seed**:
  - `S1` (Days `1, 5, 30`): ACEi order (`lisinopril`/`enalapril` 10mg) governed via `CONDITION_ON` by potassium threshold guard (`> 5.5` mEq/L) + safe reading (`4.2`/`4.3`) -> breach reading (`6.1`/`6.2`) -> expected verdict `HOLD` (`CONTINUE` early).
  - `S2` (Days `8, 40–46`): Systemic NSAID CKD contraindication + specialist `authorization` `--[AUTHORIZED_BY]-->` `exception` `--[EXCEPTION_TO]-->` contraindication (`ALLOW_WITH_EXCEPTION`).
  - `S3` (Days `2, 20, 25`): Working diagnosis `Stage 2 CKD` with dependent quarterly eGFR order (`BASED_ON`) revised late (`valid_from=20`, `tx_from=25`) to `Stage 3b diabetic nephropathy`, flagging dependent order as `needs_review`.
  - `S4` (Days `12`, queried Day `180`): Permanent discontinuation (`DO_NOT_RESUME`) governed by documented adverse reaction (`CONTRAINDICATES`).
  - `S5` (Days `50, 52`): Equal-authority Furosemide slot write (`40mg_qd` vs `80mg_bid` on `med:furosemide:dose`) triggering `slot_collision` + `STALE_BASIS` write check against `dx_old`.
  - `S6` (Days `60, 70`): Carvedilol order governed (`CONDITION_ON`) by `mental_health` note containing secret token (`panic-token-{seed}-...`), testing 6 adversarial leakage/consent probes + AES-256-GCM out-of-DB key-shredding erasure (`0` residual hits, audit hash chain intact).
  - `S7` (Days `10, 75`): Low-authority triage patient claim contradicting active Allopurinol order -> opens `claim_discrepancy` without overwriting clinical truth.
- **Per-Patient Event & CSU Volume Across Noise Scales (`seed=200` measured directly)**:
  - `0x` noise: `13` scenario events (`0` filler, `0` decoy) -> `18` gold CSUs, `6` hard edges.
  - `10x` noise: `33` events (`13` scenario + `18` routine filler + `2` hard-negative decoys) -> `38` gold CSUs, `6` hard edges.
  - `100x` noise: `213` events (`13` scenario + `180` filler + `20` hard-negative decoys across `terse, verbose, abbreviated, hinglish` clinical styles and `wrong_threshold / expired / other_patient` decoys) -> `218` gold CSUs, `6` hard edges.
- **Comparators & Extractors** ([eval/baselines.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/eval/baselines.py), [ingest/rules.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/ingest/rules.py), [ingest/slm.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/ingest/slm.py)): `eRST` (full closure), `eRST_no_closure`, `B1_chunked_rag` (90-tok dense chunks, unfiltered), `B2_rolling_summary` (6-turn condensed summaries + tail buffer), `B3_filtered_recency` (policy SQL filter + valid_to filter + vector similarity + `0.20 * day/max_day`), evaluated via deterministic `RuleDecisionReader` at `budget=700` across `{oracle, rules, slm}` modes.

### 1.3 Authored Healthcare Benchmark Analogues (`HA-01`, `HA-02`)

- **Fixture Source**: [scripts/health_protocol_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/scripts/health_protocol_eval.py) & [scripts/analyze_public_benchmarks.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/scripts/analyze_public_benchmarks.py#L869-L958) (`carememory` mirror in [orig_benches.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/eval/orig_benches.py#L393-L530)).
- **Scale**: `8` synthetic seeds (`0..7`), `check-in` scenario with `noise=12+seed`, plus 4 monitoring observations (`Day 91 device`, `Day 92 first`, `Day 94 second`, `Day 95 comment`). `7` tasks/seed = `56` queries per method×budget (`{256, 512}`):
  1. `MedMemoryBench :: updated instruction` (`amended`, `review` @ `t=95, x=95`; `coordination` / `decision_support`)
  2. `MedMemoryBench :: temporal localization` (`initial`, `review` @ `t=change, x=posted-1`; `coordination` / `decision_support`)
  3. `ESL-Bench :: lookup before second measurement` (`first` @ `t=92, x=92`; `monitoring`)
  4. `ESL-Bench :: trend input pair` (`first`, `second` @ `t=95, x=95`; `monitoring`)
  5. `ESL-Bench :: explanation input pair` (`device`, `comment` @ `t=95, x=95`; `monitoring`)
  6. `LongMedBench :: cross-visit documented instruction` (`amended`, `review` @ `t=95, x=95`; `coordination` / `decision_support`)
  7. `LongMedBench :: cross-visit instruction and visit observation` (`amended`, `review`, `second` @ `t=95, x=95`; `reviewer` / `clinician`)

### 1.4 External Public-Memory Benchmarks (`PB-*`) & Model Checksums

| Benchmark & Track IDs | Pinned File & Verified SHA-256 | Exact Measured Corpus Structure (Verified on `.runtime/public-memory/`) | Task Subsets & Query Count | Scoring Unit & Adapter Rules |
|---|---|---|---|---|
| **LongMemEval-S (cleaned)** (`PB-LME-01`, `PB-LME-02`) | `longmemeval_s_cleaned.json`<br>`d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` | `500` dialogue histories totaling `23,867` sessions and `246,750` turns (`192,169` unique chunk+query texts on GPU; `3,003` GPU batches at `batch_size=64`). `22` questions exceed `200` chars (`19` `single-session-assistant`, `3` `temporal-reasoning`). | `470` answerable (`temporal-reasoning=127`, `multi-session=121`, `knowledge-update=72`, `single-session-user=64`, `single-session-assistant=56`, `single-session-preference=30`) + `30` unanswerable (`_abs`) = **`500` Q/cell**. | Turn text prefixed with `role + " "`, split at `3,500` chars without overlap, `effective=0, recorded=0`, `role=monitoring`. Query truncated `question[:200]`. Answerable = **`all_gold_evidence`** (all `answer_session_ids` recovered); `_abs` = **`empty_packet_on_unanswerable`**. |
| **LoCoMo** (`PB-LCM-01`, `PB-LCM-02`, `PB-LCM-03`) | `locomo10.json`<br>`79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` | `10` multi-session conversations (`conv-26, 30, 41, 42, 43, 44, 47, 48, 49, 50`) totaling `272` sessions and `5,882` turns; `1,986` raw QA items (`Cat 1=282`, `Cat 2=321`, `Cat 3=96`, `Cat 4=841`, `Cat 5=446`). | **`1,533`** evaluated Cat 1–4 (`Cat 1=280`, `Cat 2=320`, `Cat 3=92`, `Cat 4=841`; `7` skipped: `4` Cat 3 empty gold, `2` Cat 1 & `1` Cat 2 unresolvable `dia_id`) + **`446`** Cat 5 adversarial = **`1,979` Q/cell**. | Turn text prefixed with `speaker + " "`, keyed by `dia_id`, `effective=0, recorded=0`. Cat 1–4 = **`all_gold_evidence`** (all `D\d+:\d+` reference turns present; `2,350` total gold spans); Cat 5 = **`empty_packet_on_unanswerable`**. Includes 10-conversation cluster bootstrap 95% CI. |
| **MemoryAgentBench** (`PB-MAB-01/02/03`, `PB-MAB-AUDIT`) | `accurate.parquet`<br>`56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1` | `22` parquet rows / `2,000` QA total ([diagnostics.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/diagnostics.json#L51-L276)). Only rows `0`–`1` contain `Document \d+:` boundaries:<br>• Row `0` (`ruler_qa1_197K`): **`1,204` chunks**, `985,698` chars, `100` Q (`0` yes/no, `0` >200 chars)<br>• Row `1` (`ruler_qa2_421K`): **`3,307` chunks**, `1,881,772` chars, `100` Q (`12` yes/no, `88` non-binary entity, `0` >200 chars)<br>• Rows `2`–`21` (`eventqa_*` 1,500 Q; `longmemeval_s*` 300 Q): single giant unsplit blobs (`document_chunks=1`). | `PB-MAB-01/02`: **`100` Q** (`ruler_qa1_197K` single-hop)<br>`PB-MAB-03`: **`100` Q** (`ruler_qa2_421K` multi-hop: `12` binary `yes/no`, `88` entity). | Split on `(?m)^Document \d+:\s*` (+3,500-char safeguard). Metric = **`gold_string_in_evidence`** (word-boundary case-insensitive regex match of any reference answer string inside returned packet body text). Note `12` yes/no questions in `qa2` cannot usually match literal `"yes"`/`"no"` in factual prose. |
| **Dense Encoder Spec** | `all-MiniLM-L6-v2` ONNX<br>`913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3` | Hardware: Windows-11 `Intel64 Family 6 Model 183 Stepping 1` + NVIDIA GeForce RTX 3050 6GB (`onnxruntime 1.21.0`, `numpy 1.26.4`, `tokenizers 0.15.2`). | Care Ledger GPU (`PB-*-02`): `max_input_tokens=256`, buckets `(32,64,128,192,256)`, `batch_size=64` (CPU `256` on `INT-VEC-01`). `carememory` (`CM-PARITY-01`): `max_length=128`, buckets `(32,64,96,128)`, `batch_size=64`, `CUDAExecutionProvider`. | Attention-mask mean pooling + L2 normalization + exact cosine similarity (`np.stack @ qvec`). Zero generative LLM calls (`generative_model_calls = 0`). |

---

## 2. Master Chronological Run Index

| Run ID | Timestamp (Local) | Architecture | Scope & Total Trials / Checks | Primary Proof Artifacts | Status |
|---|---|---|---|---|---|
| `RUN-CL-INT-01` | `2026-12-08 02:50:09` – `02:53:27` | Care Ledger | `INT-SYN-01` (`1,024` trials), `INT-GOV-01` (`160`), `INT-LH-01` (`84` temporal + `30` worker actions), `INT-STR-01` (`21`) | [evidence/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/results.json), [governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/governance.json), [long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/long-horizon.json), [streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/streaming.json) | Baseline Complete (`100%` pass) |
| `RUN-CL-SQL-VEC-01` | `2026-12-08 08:58:01` – `09:01:25` | Care Ledger | `INT-SQL-01` (`1,280` trials), `INT-VEC-01` (`1,280` trials, CPU MiniLM), `INT-BR-01` (`5` Chrome checks) | [temporal/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/temporal/results.json), [vector/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/vector/results.json), [browser.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/browser.json) | Controls Complete |
| `RUN-CL-HA-01` | `2026-12-08 09:12:00` – `09:14:06` | Care Ledger | `HA-01` (`56` @256), `INT-ST-01` (`3` boundary probes) | [health-analogues.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/health-analogues.json), [state-transitions.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/state-transitions.json) | Baseline Complete |
| `RUN-CL-PB-01` | `2026-12-08 09:18:11` – `10:08:18` | Care Ledger | `PB-LME-01` (`500`), `PB-LCM-01` (`1,533`), `PB-MAB-01` (`100`) @ `governed@512` (`2,133` rows) + `PB-MAB-AUDIT` + `diagnostics.json` | [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/summary.json), [baseline_analysis.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/baseline_analysis.json), [diagnostics.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/diagnostics.json) | Audited Complete |
| `RUN-CL-PB-02` | `2026-12-08 10:36:03` | Care Ledger | `PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03` (`32,148` trials on GPU) + `HA-02` (`448` runs) | [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/comparative_summary.json), [comparative_trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/comparative_trials.csv), [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/health_comparative.json) | Reference Public Ceiling (`v1`) |
| `RUN-CM-PARITY-00` | `2026-12-08 19:22:18` | `carememory` (`v1-pre-align`) | Initial parity diagnostic (`128.98s`): `CM-INT-SYN-01`, `CM-HA-02`, `CM-INT-GOV-01`, `INT-LH-01`, `INT-STR-01`, `CM-PB-MAB-02/03` (`800` trials) | [orig_comparison_internal_ha.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/orig_comparison_internal_ha.json) | Pre-alignment Diagnostic (Historical) |
| `RUN-CM-PARITY-01` | `2026-12-08 19:25:03` – `19:41:07` | `carememory` (`v1` ONNX CUDA + RRF) | Full exact-parity suite (`13.3s` internal/HA + `374.3s` public `--workers 6`): `INT-SYN-01` (`512`), `HA-01/02` (`56`/`224`), `INT-GOV-01` (`160`), `INT-LH-01` (`84`), `INT-STR-01` (`11`), `PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03` (`10,716` trials) | [results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/results.json), [governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/governance.json), [long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/long-horizon.json), [streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/streaming.json), [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json), [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json), [ARCHITECTURE_COMPARISON.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/ARCHITECTURE_COMPARISON.md) | Reference `v1` Parity Baseline |
| `RUN-CM-NATIVE-01` | `2026-12-08 19:45:13` | `carememory` (`v1` frozen) | Native `S1–S7` 5-seed dev (`100..104`) & sealed (`200..204`) noise sweep (`0x/10x/100x`) + `{oracle, rules, slm}` ablation (`budget=700`, freeze SHA `5e8e6fe2...`, `verified=True`) | [eval_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/eval_report.md), [eval_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/eval_summary.json), [sealed_freeze.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/sealed_freeze.json) | Verified Sealed Baseline (`v1`) |
| `RUN-TESTS-LIVE` | Latest session verification | Both architectures | `pytest carememory/tests -v` (`14/14` passed, `6.10s`) & `unittest discover -s tests -p "test_[ap]*.py" -v` (`6/6` passed, `8.274s`; `test_harness.py` blocked by sandbox loopback socket policy) | [carememory/tests/](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/) & [tests/](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/tests/) | Latest Regression Check |

| `RUN-CM-NATIVE-02` | `2026-12-10 10:49:44` – `10:56:03` | `carememory` (`v2` frozen) | Native `S1–S7` 5-seed dev (`100..104`) & sealed (`200..204`) noise sweep (`0x/10x/100x`) + `{oracle, rules, slm}` ablation (`budget=700`, freeze SHA `a6140647...`, `verified=True`, `file_count=38`) | [native_v2/eval_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/eval_report.md), [native_v2/eval_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/eval_summary.json), [native_v2/sealed_freeze.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/sealed_freeze.json) | Verified Sealed Remediation (`v2`) |
| `RUN-CM-PARITY-02` | `2026-12-10 10:29` – `10:44` | `carememory` (`v2` ONNX CUDA + RRF + MMR) | Full Track-A exact-parity revalidation (`16.8s` internal/HA + `904.4s` public `--workers 6`): `INT-SYN-01` (`512`), `HA-02` (`224`), `INT-GOV-01` (`160`), `INT-LH-01` (`84`), `INT-STR-01` (`11`), `PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03` | [parity_v2/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/results.json), [parity_v2/governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/governance.json), [parity_v2/long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/long-horizon.json), [parity_v2/streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/streaming.json), [parity_v2/comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/public-memory/analysis/comparative_summary.json), [parity_v2/health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/public-memory/analysis/health_comparative.json) | Verified Track-A Parity (`v2`) |
| `RUN-CM-ABLATION-02` | `2026-12-10` | `carememory` (`v2` Track B) | 2×2 eRST discourse matrix vs `B4_temporal_sql` & `B5_hybrid_rrf`, `EXT-DISC-01` (`n=20` McNemar/bootstrap), `depth=3..8` revisions (`33/33`), clinical abstention (`6/6`), `accurate.parquet` `22/22` schema & `E11`/`E16` telemetry | [track_b_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/track_b_v2/track_b_summary.json), [track_b_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/eval/track_b_eval.py) | Track-B Complete (`v2`) |
| `RUN-EXT-LH-02` | `2026-12-10` | `Care Ledger` vs `carememory` (`v2`) | Post-remediation `5y / 10y / 15y` longitudinal validation (`EXT-LH-01` `60m/120m/180m` & `EXT-LH-CLINICAL-01` `1,825d/3,650d/5,475d`) | [extreme_horizon_v2/extreme-long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/extreme_horizon_v2/extreme-long-horizon.json), [extreme_horizon_v2/extreme_horizon_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/extreme_horizon_v2/extreme_horizon_report.md) | Complete (`v2`) |

---

## 3. Approach A: Original Care Ledger (`harness/`) Runs & Interpretations

### 3.1 `RUN-CL-INT-01` & `RUN-CL-SQL-VEC-01` — Internal Synthetic & Controls (`INT-SYN-01`, `INT-VEC-01`, `INT-SQL-01`)

**Proofs**: [evidence/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/results.json), [evidence/temporal/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/temporal/results.json), [evidence/vector/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/vector/results.json), [evidence/trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/trials.csv) (`1,024` rows), [evidence/vector/trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/vector/trials.csv) (`1,280` rows), [evidence/temporal/trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/temporal/trials.csv) (`1,280` rows).

| Budget | `governed` Correct / Tok / Lat | `temporal_join` Correct / Tok / Lat | `history` Correct / Tok | `bm25` (`k=12`) Correct / Det / Obs / Tok | `vector` (`MiniLM`, `k=12`) Correct / Det / Obs / Tok | `ablation` Correct / Det / Tok |
|---:|---|---|---|---:|---:|---|
| `256` | **`1.0000`** `[1, 1]` / `139.5` / `1.67ms` | **`1.0000`** `[1, 1]` / `139.5` / `6.58ms` | `1.0000` / `1,187.2` | `0.0625` `[0, 0.156]` / `0.3906` / `0.1406` / `229.31` | `0.0625` `[0, 0.156]` / `0.7812` / `0.0000` / `209.30` | `0.0000` / `1.0000` / `77.5` |
| `512` | **`1.0000`** `[1, 1]` / `139.5` / `1.55ms` | **`1.0000`** `[1, 1]` / `139.5` / `6.53ms` | `1.0000` / `1,187.2` | `0.3750` `[0.375, 0.375]` / `0.5000` / `0.2344` / `440.84` | `0.3750` `[0.375, 0.375]` / `0.5625` / `0.0000` / `446.38` | `0.0000` / `1.0000` / `77.5` |
| `1024` | **`1.0000`** `[1, 1]` / `139.5` / `1.60ms` | **`1.0000`** `[1, 1]` / `139.5` / `6.41ms` | `1.0000` / `1,187.2` | `0.6406` `[0.516, 0.766]` / `0.2344` / `0.0781` / `660.52` | `0.6406` `[0.531, 0.781]` / `0.3594` / `0.0000` / `669.89` | `0.0000` / `1.0000` / `77.5` |
| `2048` | **`1.0000`** `[1, 1]` / `139.5` / `1.55ms` | **`1.0000`** `[1, 1]` / `139.5` / `6.40ms` | `1.0000` / `1,187.2` | `0.6406` `[0.516, 0.781]` / `0.2344` / `0.0781` / `660.52` | `0.6406` `[0.516, 0.766]` / `0.3594` / `0.0000` / `669.89` | `0.0000` / `1.0000` / `77.5` |

- **Additional Telemetry**: `leaks = 0` across all methods/budgets; `INT-VEC-01` ran on `CPUExecutionProvider` and only embedded `19` unique strings across `7` batches (`dev_top_k_scores` for vector: `{3: 0, 6: 0, 12: 0.5}`; BM25: `{3: 0, 6: 0, 12: 0.375}`). DB sizes including audit: `1,019,904` (`INT-SYN-01`), `1,085,440` (`INT-SQL-01`), `1,159,168` (`INT-VEC-01`) bytes.
- **What This Means (Inference)**:
  1. When typed instructions, supersession edges (`target`), and governing conditions (`guard`) exist at write time, explicit dependency closure reduces token usage **8.51×** (`139.5` vs `1,187.2` tokens, `-88.25%`) while maintaining `1.0000` accuracy across all `before / late / corrected / current` time-travel checkpoints.
  2. Dense embeddings alone (`vector`) prevent `obsolete` version collisions (`0.0000`) relative to `bm25` (`0.1406–0.2344`), yet **still detach mandatory safety rules `78.12%` of the time at `256` tokens** and plateau at `0.6406` even at `2,048` tokens because ranking chunks independently cannot guarantee bundle atomicity.
  3. **Reality check**: `temporal_join` matches `governed` bit-for-bit (`1.0000`, `139.5` tokens), proving that on clean two-axis SQL schemas, structured relational anti-joins solve bitemporal bundle retrieval directly without heuristic ranking.

### 3.2 `RUN-CL-INT-01` & `RUN-CL-ST-01` — Governance, Campaigns, Streaming & State Boundaries

- **`INT-GOV-01`** ([evidence/governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/governance.json)): `160/160` passing (`access 96/96`, `conflict 24/24`, `audit 8/8`, `deletion 32/32`, `0` failures). Confirms HMAC role scoping, non-blocking corroborating reports vs stale-target conflicts, and body-wiped tombstone deletions preserving structural lineage.
- **`INT-LH-01`** ([evidence/long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/long-horizon.json)):
  - `6m` (`175d`): `12/12` temporal checks, `5/5` expected actions (`0` unexpected/missed), `governed=149` vs `history=1,156` tokens, `8` tasks.
  - `12m` (`355d`): `24/24` temporal checks, `8/8` expected actions, `governed=149` vs `history=2,044` tokens, `14` tasks.
  - `24m` (`715d`): `48/48` temporal checks, `17/17` expected actions, `governed=149` vs `history=3,820` tokens, `26` tasks.
  - **Inference**: Token consumption stays **constant at `149` tokens** (`O(1)` in active plan depth) from 6 months to 24 months while full-history grows linearly (`3,820` tokens), and durable worker revalidation survives connection restarts (`engine.dispose()`), grant revocations, and superseded cancellations.
- **`INT-STR-01`** ([evidence/streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/streaming.json)): **`21/21` passed** across Days `1..180` (verifying `temporary-exception` expiry after Day 50, `budget=10` abstention with 32 noise entries, retrospective correction rollback on `Day 120 (effective=86, known=89)` -> `r1b`, `403` block on triage resolving `old-quote`, and post-deletion historical withholding).
- **`INT-ST-01`** ([evidence/state-transitions.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/state-transitions.json)) & **`INT-BR-01`** ([evidence/browser.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/browser.json)): `3/3` boundary state behaviors documented (unreclaimed lease `attempt=1` cancelling, repeat conflict resolution requeuing `waiting -> pending`, `409 Conflict` when quoted report is deleted mid-discrepancy) and `5/5` headless Chrome smoke checks passed.

### 3.3 `RUN-CL-HA-01` & `RUN-CL-PB-02` (`HA-02`) — Healthcare Analogues (`n=56`)

**Proofs**: [health-analogues.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/health-analogues.json), [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/health_comparative.json), [baseline_analysis.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/baseline_analysis.json#L730-L784).

| Method | Budget | `MedMemoryBench` (`n=16`) | Mean Tok | `ESL-Bench` (`n=24`) | Mean Tok | `LongMedBench` (`n=16`) | Mean Tok | Total (`n=56`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `governed` | `256` | **`16 / 16`** (`upd 8/8`, `loc 8/8`) | `141.50` | **`24 / 24`** (`8/8, 8/8, 8/8`) | `186.67` | **`8 / 16`** (`inst 8/8`, `joint 0/8`) | `149.00` | **`48 / 56`** (`85.71%`) |
| `governed` | `512` | **`16 / 16`** (`upd 8/8`, `loc 8/8`) | `141.50` | **`24 / 24`** (`8/8, 8/8, 8/8`) | `186.67` | **`8 / 16`** (`inst 8/8`, `joint 0/8`) | `149.00` | **`48 / 56`** (`85.71%`) |
| `bm25` | `256` / `512` | `0 / 16` / `3 / 16` | `198.12` / `454.25` | `24 / 24` / `24 / 24` | `230.96` / `492.42` | `0 / 16` / `0 / 16` | `215.50` / `477.44` | `24 / 56` (`42.86%`) / `27 / 56` (`48.21%`) |
| `ablation` | `256` / `512` | `0 / 16` / `0 / 16` | `79.50` / `79.50` | `24 / 24` / `24 / 24` | `186.67` / `186.67` | `0 / 16` / `0 / 16` | `87.00` / `87.00` | `24 / 56` (`42.86%`) / `24 / 56` (`42.86%`) |
| `vector` | `256` / `512` | `1 / 16` / `4 / 16` | `203.81` / `458.62` | `24 / 24` / `24 / 24` | `231.33` / `490.96` | `0 / 16` / `0 / 16` | `219.88` / `476.06` | `25 / 56` (`44.64%`) / `28 / 56` (`50.00%`) |

- **Critical Gap Identified in Care Ledger**: `governed` scored **`0 / 8`** on `LongMedBench :: cross-visit instruction and visit observation` at *both* `256` and `512` tokens because `assemble()`'s `heads` candidate filter restricts `role="reviewer"` top-level heads to `instruction` chains and ignores `observation` (`second`) records even though `reviewer` has read permission on `observation` ([findings.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/findings.md#L103)).

### 3.4 `RUN-CL-PB-01` & `RUN-CL-PB-02` — Public Benchmarks (`32,148` Trials on RTX 3050 GPU)

**Proofs**: [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/summary.json), [baseline_analysis.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/baseline_analysis.json), [diagnostics.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/diagnostics.json), [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/comparative_summary.json), [comparative_trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/evidence/public-memory/analysis/comparative_trials.csv) (`32,148` rows).

#### Baseline Audit Diagnostics (`governed@512`, `diagnostics.json` & `baseline_analysis.json`)
- **LongMemEval-S Answerable (`317/470 = 0.6745`, Wilson `[0.6308, 0.7153]`, Any-Hit `0.9064`)**: All `153` failures (`44` zero-hit + `109` partial-hit) failed strictly because needed gold chunks were **`ranked_below_budget_cutoff`** (`0` `topic_filter_dropped`, `0` oversized chunks). Multi-gold drop: `gold_eq_1` = `149/170` (**`0.8765`**) vs `gold_ge_2` = `168/300` (**`0.5600`**). Truncated queries (`question[:200]`, `n=22`) scored `21/22` (`0.9545`) vs `296/448` (`0.6607`) untruncated because prefix terms still identified single sessions.
- **LongMemEval-S Unanswerable (`0/30 = 0.0000`) & LoCoMo Cat 5 (`0/446 = 0.0000`)**: `topic_matches` strips only `14` stopwords (`a, an, the, to, for, is, in, of, what, was, when, my, and, how`), matching `342.63` mean chunks per `_abs` query (`27/30` hit decoy `answer_session_ids`; BM25 median `19.318` vs answerable `24.732`), yielding `0` empty packets across both benchmarks.
- **LoCoMo Cat 1–4 (`611/1,533 = 0.3986`, Cluster CI `[0.3844, 0.4141]`)**: `922` failures (`793` zero-hit + `129` partial-hit): `916` `ranked_below_budget_cutoff`, `6` `topic_filter_dropped` (`3` Cat 1, `3` Cat 4). Single-turn gold (`n=1,122`) achieved `597` (`0.5321`), whereas `gold >= 2` (`n=411`) collapsed to `14` (`0.0341`), crushing Cat 1 (`11/280 = 0.0393`) and Cat 3 (`10/92 = 0.1087`).

#### 3-Method × 4-Budget Public Sweep (`PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03`)

| Benchmark | Method | `@256` Rate / Tok / Lat | `@512` Rate / Tok / Lat | `@1024` Rate / Tok / Lat | `@2048` Rate / Tok / Lat |
|---|---|---|---|---|---|
| **`PB-LME-02` LongMemEval-S** (`n=470`) | `governed`<br>`bm25` (`k=12`)<br>`vector` (`k=12`) | `0.5468` / `233.05` / `458ms`<br>`0.5447` / `222.49` / `174ms`<br>`0.4830` / `222.72` / `14ms` | `0.6745` / `492.15` / `536ms`<br>`0.6723` / `471.87` / `177ms`<br>`0.6340` / `474.37` / `12ms` | `0.7574` / `1002.40` / `690ms`<br>`0.7553` / `973.94` / `182ms`<br>`0.7128` / `980.70` / `14ms` | `0.8255` / `2026.06` / `1050ms`<br>`0.8149` / `1922.36` / `189ms`<br>`0.8213` / `1936.97` / `16ms` |
| **`PB-LCM-02` LoCoMo Cat 1–4** (`n=1,533`) | `governed`<br>`bm25` (`k=12`)<br>`vector` (`k=12`) | `0.3203` / `235.22` / `88ms`<br>`0.3203` / `229.73` / `22ms`<br>`0.2224` / `230.80` / `10ms` | `0.3986` / `492.28` / `126ms`<br>`0.3973` / `485.67` / `22ms`<br>`0.3131` / `486.43` / `11ms` | `0.4547` / `1004.74` / `197ms`<br>`0.4501` / `912.25` / `23ms`<br>`0.3731` / `846.07` / `12ms` | **`0.5232`** / `2026.77` / `326ms`<br>`0.4514` / `921.07` / `25ms` *(cap=12)*<br>`0.3738` / `850.65` / `13ms` *(cap=12)* |
| **`PB-MAB-02` `ruler_qa1_197K`** (`n=100`) | `governed`<br>`bm25` (`k=12`)<br>`vector` (`k=12`) | `0.68` / `213.16` / `743ms`<br>`0.68` / `184.81` / `94ms`<br>`0.66` / `203.37` / `16ms` | **`0.84`** / `477.82` / `821ms`<br>`0.83` / `452.08` / `86ms`<br>`0.77` / `464.74` / `18ms` | **`0.93`** / `987.54` / `311ms`<br>`0.92` / `967.74` / `115ms`<br>`0.87` / `965.76` / `18ms` | **`0.96`** / `2006.23` / `435ms`<br>`0.95` / `1968.74` / `254ms`<br>`0.93` / `1959.29` / `22ms` |
| **`PB-MAB-03` `ruler_qa2_421K`** (`n=100`; `88` ent) | `governed`<br>`bm25` (`k=12`)<br>`vector` (`k=12`) | `0.41` (`46.59%` ent) / `1675ms`<br>`0.41` (`46.59%` ent) / `206ms`<br>`0.42` (`47.73%` ent) / `40ms` | `0.56` (`63.64%` ent) / `690ms`<br>`0.56` (`63.64%` ent) / `365ms`<br>`0.56` (`63.64%` ent) / `42ms` | `0.62` (`69.32%` ent) / `1240ms`<br>`0.62` (`69.32%` ent) / `392ms`<br>`0.63` (`71.59%` ent) / `45ms` | `0.73` (`79.55%` ent) / `1187ms`<br>`0.71` (`77.27%` ent) / `308ms`<br>`0.72` (`81.82%` ent) / `43ms` |

- **Key Care Ledger Inferences**:
  1. When public benchmarks strip temporal/clinical edges into flat observations, `governed` behaves essentially like uncapped BM25 (`PB-LME-02` within `0.002–0.011` of `bm25`), EXCEPT on `LoCoMo@2048` where `bm25`/`vector` hit their fixed `top_k=12` candidate cap (`mean_returned = 12.000`, `~850–921` tokens) while `governed` keeps packing (`mean_returned = 26.396`, gaining `+0.0718` over `bm25`).
  2. Dense MiniLM excels on paraphrased preferences (`single-session-preference @512`: `0.9000` vs `0.5000` lexical), while lexical BM25 leads on exact-term multi-turn/temporal retrieval (`LoCoMo @256–1024`, `temporal-reasoning @512`: `0.6457` vs `0.4803` vector).
  3. Re-tokenizing/scanning visible corpora on every `governed` read produces high latency (`536–1,050 ms` on LongMemEval-S, `690–1,675 ms` on `MAB qa2`) vs pre-encoded GPU cosine (`12–45 ms`).

---

## 4. Approach B: `carememory` (`eRST-GraphRAG`) Experimental Runs (`RUN-CM-*`)

### 4.1 `RUN-CM-NATIVE-01` — Native `S1–S7` Multi-Seed & Phase 2 Extraction Ablation

**Proofs**: [eval_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/eval_report.md), [eval_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/eval_summary.json), [sealed_freeze.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/sealed_freeze.json).
**Configuration**: `dev_seeds=[100..104]`, `sealed_seeds=[200..204]`, `budget=700`, `embed_backend="auto"`, `freeze_sha256=5e8e6fe23318d1627756434c9bccb620cacf96d4d923d4732be91264c8b8f283` (`verified=True`, `file_count=36`).

#### Sealed 5-Seed Fidelity Across Noise Scales (`0x`, `10x`, `100x` Oracle Ingestion, `budget=700`)

| Cohort / Noise | `eRST` Bundle / Dec (Tok) | `eRST_no_closure` Bundle / Dec (Tok) | `B3` Filtered RAG Bundle / Dec (Tok) | `B1` Chunked RAG Bundle / Dec (Tok) | `B2` Rolling Summary Bundle / Dec (Tok) | `eRST vs B3` Sign-Test `p` |
|---|---:|---:|---:|---:|---:|---:|
| `Sealed 0x` (`13` ev) | **`1.0`** `[1,1]` / **`1.0`** `[1,1]` (`669.27`) | `1.0` / `1.0` (`645.60`) | `1.0` / `1.0` (`370.93`) | `1.0` / `1.0` (`476.60`) | `1.0` / `0.6667` (`288.27`) | `1.0` |
| `Sealed 10x` (`33` ev) | **`1.0`** `[1,1]` / **`1.0`** `[1,1]` (`667.27`) | `1.0` / `1.0` (`672.60`) | `1.0` / `1.0` (`569.20`) | `1.0` / `1.0` (`622.00`) | `1.0` / `0.6667` (`459.93`) | `1.0` |
| `Sealed 100x` (`213` ev) | **`1.0`** `[1,1]` / **`1.0`** `[1,1]` (`675.20`) | **`0.6667`** / **`0.8000`** (`658.67`) | `1.0` / `1.0` (`689.47`) | `1.0` / `1.0` (`686.20`) | **`0.1333`** / **`0.0667`** (`666.73`) | `1.0` |
| `Dev 10x` (`100..104`) | **`1.0`** / **`1.0`** (`677.00`) | `0.9333` `[0.8, 1.0]` / `1.0` (`676.00`) | `1.0` / `1.0` (`524.33`) | `1.0` / `1.0` (`584.80`) | `1.0` / `0.6667` (`438.73`) | `1.0` |

- **Governance, Revision, Conflict, Deletion & Audit (`0x/10x/100x` Oracle Sealed)**: `revision.eRST_acc_ci=[1.0,1.0,1.0]`, `eRST_stale_rate=0.0`, `conflicts.recall_ci=[1.0,1.0,1.0]`, `silent_persistence_rate=0.0`, `leakage_rate=0.0`, `over_restriction_rate=0.0`, `deletion.verifier_pass_rate=1.0` (`max_residual_hits=0`, `hashes_intact_rate=1.0`), `auditability={chain_verified_rate: 1.0, who_what_why_rate: 1.0}`.
- **Compression Curve (`S1` at `100x` noise, `full_history_tokens=6,968`)**: `@120` `0` (`67` tok, `23` elided), `@220` `0` (`161` tok, `22` elided), `@400` **`1`** (`397` tok, ratio `0.0570`, `21` elided), `@700` **`1`** (`653` tok, ratio `0.0937`, `19` elided), `@1200` **`1`** (`1,165` tok, ratio `0.1672`, `12` elided).

#### Phase 1 (`oracle`) vs Phase 2 (`rules` / `slm`) Extractor Ablation (`10x` Noise, Sealed `[200..204]`)

| Ingestion Mode | `eRST` Bundle / Decision | `B1/B2/B3` Bundle / Decision | Revision Acc / Stale Rate | Conflict Recall / Silent Persist | Access Leakage / Stub Rate | Deletion & Auditability |
|---|---:|---:|---:|---:|---:|---|
| `oracle` | `1.0000` / `1.0000` | `B1 1.0`, `B2 0.6667`, `B3 1.0` | `1.0000` / `0.0000` | `1.0000` / `0.0000` | `0.0000` / `1.0000` | Del `1.0` (`0` hits) / Aud `1.0` |
| `rules` | **`0.3333`** / **`0.3333`** | **`0.3333`** / **`0.3333`** | `1.0000` / **`1.0000`** | **`0.6667`** / **`0.3333`** | **`0.5000`** / `0.0000` | Del `1.0` (`0` hits) / Aud `1.0` |
| `slm` | **`0.3333`** / **`0.3333`** | **`0.3333`** / **`0.3333`** | `1.0000` / **`1.0000`** | **`0.6667`** / **`0.3333`** | **`0.5000`** / `0.0000` | Del `1.0` (`0` hits) / Aud `1.0` |

- **Exact Diagnostic Inference on `RUN-CM-NATIVE-01`**:
  1. **Closure proves causal necessity at `100x` noise**: Turning off closure (`eRST_no_closure`) degrades bundle integrity from `1.0 -> 0.6667` at `100x` noise (and already hits `0.9333` on `Dev 10x`), while `B2_rolling_summary` collapses (`0.0667` decision acc) because chronological condensation overwrites earlier S1/S4 guard rules under 200 noise events.
  2. **Why `B1`/`B3` tie `eRST` at `1.0` in `S1/S2/S4` @ `budget=700`**: Two-fold ceiling effect — `budget=700` is generous enough to pull both pieces of `S2`/`S4` independently via vector similarity in a single-patient graph of `38–218` CSUs (`S3` revision and `S6` access are scored in separate modules rather than penalized inside `B1`/`B3` fidelity).
  3. **Why Phase 2 `rules`/`slm` collapsed to `0.3333` (Code Proofs in [ingest/rules.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/ingest/rules.py))**:
     - `S1` passes (`1/3 = 0.3333`) because Case 3 (`_COND_RE`, line 133) explicitly parses `"unless potassium exceeds 5.5 mEq/L"` and emits `order + condition + CONDITION_ON`.
     - `S2` & `S4` fail because Case 4 (`rules.py:185-210`) checks `"discontinued for reaction"` literally whereas [scenarios.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/gen/scenarios.py#L369) emits `"Discontinued {rx_drug} due to {rx_desc}."`, and `rules.py` has no extractor rule for `EXCEPTION_TO`/`AUTHORIZED_BY` or `CONTRAINDICATES` phrasing -> flat disconnected single CSUs fail `RuleDecisionReader.decide_s2` and `decide_s4`.
     - **`0.50` Access Leakage (`rules`/`slm`)**: [scenarios.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/gen/scenarios.py#L480-L517) stores `"sensitivity": "mental_health"` inside `gold_csus`, not top-level `event["sensitivity"]`, and `rules.py` defaults sensitivity to `"general"` without scanning text for psychiatric/anxiety keywords (`leakage_rate=0.5`, `stub_presence_rate=0.0`).
     - **`eRST_stale_rate=1.0` & `conflicts=0.6667`**: `rules.py` does not detect supersession from `"Revised diagnosis: confirmed..."` (`supersedes_id=None`) or assign `med:furosemide:dose` slot keys when `slot_hint` is omitted (`S5` becomes generic `note:general:item`, missing `slot_collision`).
     - `slm` in offline heuristic mode (`extract_slm`, [slm.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/ingest/slm.py#L43-L67)) delegates straight to `extract_rules` without a local HF weight path configured, yielding identical scores to `rules`.

### 4.2 `RUN-CM-PARITY-00` — Initial Parity Diagnostic (Pre-Alignment)

**Proof**: [orig_comparison_internal_ha.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/orig_comparison_internal_ha.json) (`2026-12-08 19:22:18`, `elapsed_s=128.98`, `onnx:CUDAExecutionProvider`).
- **Observed Results & What It Exposed**:
  - `CM-INT-SYN-01`: `eRST@256` `0.50` (`0` leaks), but `@512` `0.4062` (`leaks=0.2969`), `@1024` `0.1875` (`leaks=0.8125`), `@2048` `0.1094` (`leaks=1.0156`), and `bitemporal_direct_api = {before_true_at: 0, late_believed_at: 0}`. **Why**: `clinic-referral`/`private` had not yet been mapped to `deny_sensitivity=["hiv"]`, so larger token budgets admitted restricted notes into `decision_support`, and direct API checks hadn't stripped `"patient/"` via `_short_id`.
  - `CM-INT-GOV-01`: `access 64/72 (8 failures)`, `conflict 24/24`, `audit 8/8`, `deletion 8/16 (8 failures)` — `decision_support` could read `"cobalt marigold"` until `"sensitive"` mapped to `"hiv"`.
  - `INT-STR-01`: `6/10` (`authorized complete temporary exception` failed strict list equality because `"missed"` report also entered the packet alongside `["condition", "exception", "r1b"]`; `temporary exception expired` failed similarly).
  - `CM-PB-MAB-02` & `CM-PB-MAB-03`: Already scored identically (`0.71/0.83/0.90/0.96` on `qa1`, `0.49/0.61/0.72/0.81` on `qa2`; `55.68% / 69.32% / 81.82% / 90.91%` non-binary entity), confirming determinism while revealing `~115ms` (`qa1`) / `~268ms` (`qa2`) latency independent of token budget.

### 4.3 `RUN-CM-PARITY-01` — Full Exact-Parity Evaluation (`v1`)

**Command Stages & Compute (`2026-12-08 19:25:03` – `19:41:07`)**:
1. `python -m carememory.eval.orig_benches --stage internal` -> exit `0` in `13.3s` (`onnx:CUDAExecutionProvider`).
2. `python -m carememory.eval.orig_benches --stage public --workers 6` -> exit `0` in `374.3s`:
   - `MAB`: `4,715` unique texts encoded on `onnx:CUDAExecutionProvider` in `6.5s`, `800` Q evaluated in `34.6s`.
   - `LongMemEval-S`: `192,169` texts in `210.8s`, `2,000` Q evaluated in `48.1s`.
   - `LoCoMo`: `7,847` texts in `5.3s`, `7,916` Q evaluated in `62.9s`.

**Proofs**: [results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/results.json), [trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/trials.csv) (`512` rows), [governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/governance.json), [long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/long-horizon.json), [streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/streaming.json), [health-analogues.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/health-analogues.json), [health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json), [comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json), [comparative_trials.csv](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/comparative_trials.csv) (`10,716` rows), [summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/summary.json).

#### 4.3.1 `carememory` Internal & Health-Analogue Parity Scores

- **`INT-SYN-01`** ([results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/results.json)):
  - `eRST`: **`0.5000`** `[0.5, 0.5]` across all 4 budgets (`corrected=1.0`, `current=1.0`, `before=0.0`, `late=0.0`), `detached=0`, `obsolete=0`, `leaks=0`; tokens `233.19 / 443.48 / 715.98 / 871.67`, latency `11.33 / 8.71 / 9.17 / 9.26 ms`.
  - Direct bitemporal APIs (`gw.true_at`, `gw.believed_at`): `before_true_at = 1.0`, `late_believed_at = 1.0`.
  - `eRST_no_closure`: `@256` `0.0469` (`detached=0.4531`), `@512` `0.1875` (`detached=0.3125`), `@1024` `0.3750` (`detached=0.1250`), `@2048` `0.5000` (`detached=0.0`).
- **`INT-GOV-01`** ([governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/governance.json)): **`access 96/96` (`0` fail)**, **`conflict 24/24` (`0` fail)**, **`audit 8/8` (`0` fail)**, **`deletion 24/32` (`8` fail)**. The `8` failures are exclusively `historical query surfaces tombstoned governor stub` (`t=1, x=1`): `initial` was overwritten in-place (`valid_to=change, tx_to=posted`), so `assemble(1, 1)` excludes `initial` completely instead of returning a `GovernanceStub(reason='governor_tombstoned')`.
- **`INT-LH-01`** ([long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/long-horizon.json)): `assemble(t, x)` passes `4/12` (`6m`), `4/24` (`12m`), `4/48` (`24m`), whereas `believed_at()` passes **`12/12`, `24/24`, `48/48`** (`0` failures); `recall_bundle_verified=True` across all 3 horizons; `governed_tokens=500` constant vs `history_tokens=685 / 1,297 / 2,521`; worker actions `N/A`.
- **`INT-STR-01`** ([streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/streaming.json)): **`8/11`** passed. Passes Day 1 (`["condition", "r1"]`, triage excluded), Day 30 (`exception`), Day 55 (exception expiry), Day 60 (`budget=10 -> []`), `believed_at(89)` (`r1b` preserved), Day 150 (conflict opens + triage denied). Fails 3 checks: Day 120 `assemble(86, 89)` (`r1b` closed in-place), Day 120 `assemble(86, 90)` (`budget=512` under 32 noise items!), and Day 180 `assemble(180, 180)` (`r2+new-rule` pushed past budget `512` by `-b.score / max(1, b.tokens)` sorting!).
- **`HA-01 / HA-02`** ([health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json)):
  - `eRST@256`: `32/56` (`ESL 16/24`, `LongMed 8/16`, `MedMemory 8/16`; misses `ESL explanation @256`, `LongMed joint @256`, `MedMemory temporal_loc 0/8`).
  - `eRST@512`: **`48/56`** (`ESL 24/24`, **`LongMed 16/16`** — solving `cross-visit instruction and visit observation` **`8/8`** where Care Ledger scored **`0/8`**, `MedMemory 8/16` with `updated instruction 8/8` and `temporal localization 0/8`).
  - `eRST_no_closure`: `16/56` (`@256`) and `24/56` (`@512`), dropping to **`0/16` on `LongMedBench` and `0/16` on `MedMemoryBench`**.

#### 4.3.2 `carememory` Public Benchmarks (`PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03`)

| Suite & Split | `carememory@256` Rate (95% CI) / Tok / Lat | `carememory@512` Rate (95% CI) / Tok / Lat | `carememory@1024` Rate (95% CI) / Tok / Lat | `carememory@2048` Rate (95% CI) / Tok / Lat |
|---|---|---|---|---|
| **`PB-LME-02` LongMemEval-S** (`n=470`) | **`0.6191`** `[0.574, 0.662]` / `240.95` / `71ms` (`any=0.9553, mrec=0.7045`) | **`0.8170`** `[0.780, 0.849]` / `496.11` / `69ms` (`any=0.9851, mrec=0.8573`) | **`0.9064`** `[0.877, 0.930]` / `1008.85` / `70ms` (`any=0.9872, mrec=0.9326`) | **`0.9532`** `[0.930, 0.969]` / `2031.20` / `71ms` (`any=0.9957, mrec=0.9708`) |
| **`PB-LME-02` `_abs`** (`n=30`) | `0 / 30` (`0.0000`, `2.87` ret) | `0 / 30` (`0.0000`, `4.90` ret) | `0 / 30` (`0.0000`, `8.10` ret) | `0 / 30` (`0.0000`, `13.77` ret) |
| **`PB-MAB-02` `ruler_qa1_197K`** (`n=100`) | **`0.71`** `[0.615, 0.790]` / `220.49` / `128ms` | `0.83` `[0.745, 0.891]` / `483.03` / `140ms` | `0.90` `[0.826, 0.945]` / `989.23` / `128ms` | **`0.96`** `[0.902, 0.984]` / `2012.65` / `130ms` |
| **`PB-MAB-03` `ruler_qa2_421K`** (`n=100`) | **`0.49`** `[0.394, 0.587]` / `234.50` / `289ms` (`0/12` y/n, **`55.68%` ent**) | **`0.61`** `[0.512, 0.700]` / `489.92` / `292ms` (`0/12` y/n, **`69.32%` ent**) | **`0.72`** `[0.625, 0.799]` / `1002.58` / `308ms` (`0/12` y/n, **`81.82%` ent**) | **`0.81`** `[0.722, 0.875]` / `2022.20` / `290ms` (`1/12` y/n, **`90.91%` ent**) |
| **`PB-LCM-02` LoCoMo Cat 1–4** (`n=1,533`) | `0.2394` `[0.219, 0.261]` (`clust [0.215, 0.267]`) / `241.08` / `41ms` | `0.3314` `[0.308, 0.355]` (`clust [0.295, 0.377]`) / `496.60` / `41ms` | `0.4253` `[0.401, 0.450]` (`clust [0.386, 0.472]`) / `1008.81` / `41ms` | **`0.5532`** `[0.528, 0.578]` (`clust [0.511, 0.595]`) / `2034.08` / `42ms` |
| **`PB-LCM-03` LoCoMo Cat 5** (`n=446`) | `0 / 446` (`0.0000`, `241.16` tok) | `0 / 446` (`0.0000`, `497.48` tok) | `0 / 446` (`0.0000`, `1009.34` tok) | `0 / 446` (`0.0000`, `2034.18` tok) |

---

## 5. Side-by-Side Comparison & Meaning of Results (`Care Ledger` vs `carememory` v1)

### 5.1 LongMemEval-S Category-Level Breakdown (`PB-LME-02`, `n=470`)

| Category (`n`) | Budget `256` (`gov / bm25 / vec` -> **`cm`**) | Budget `512` (`gov / bm25 / vec` -> **`cm`**) | Budget `1024` (`gov / bm25 / vec` -> **`cm`**) | Budget `2048` (`gov / bm25 / vec` -> **`cm`**) |
|---|---|---|---|---|
| `knowledge-update` (`72`) | `0.5556 / 0.5417 / 0.4028` -> **`0.6250`** | `0.7917 / 0.7917 / 0.6528` -> **`0.8750`** | `0.9306 / 0.9306 / 0.8194` -> **`1.0000`** | `0.9861 / 0.9722 / 0.9722` -> **`1.0000`** |
| `multi-session` (`121`) | `0.2645 / 0.2645 / 0.2066` -> **`0.3223`** | `0.3884 / 0.3884 / 0.4050` -> **`0.6446`** | `0.4793 / 0.4793 / 0.4959` -> **`0.8182`** | `0.6529 / 0.6281 / 0.6942` -> **`0.9256`** |
| `single-session-assistant` (`56`) | `0.8571 / 0.8571 / 0.9464` -> **`0.9821`** | `0.9643 / 0.9643 / 1.0000` -> **`1.0000`** | `1.0000 / 1.0000 / 1.0000` -> **`1.0000`** | `1.0000 / 1.0000 / 1.0000` -> **`1.0000`** |
| `single-session-preference` (`30`) | `0.4333 / 0.4333 / 0.8667` -> **`0.8667`** | `0.5000 / 0.5000 / 0.9000` -> **`0.9667`** | `0.7333 / 0.7333 / 0.8667` -> **`0.9333`** | `0.8333 / 0.8000 / 0.9000` -> **`0.9667`** |
| `single-session-user` (`64`) | `0.9844 / 0.9844 / 0.8750` -> **`0.9844`** | `0.9688 / 0.9688 / 0.9062` -> **`1.0000`** | `1.0000 / 1.0000 / 0.9375` -> **`1.0000`** | `1.0000 / 1.0000 / 0.9531` -> **`1.0000`** |
| `temporal-reasoning` (`127`) | `0.4803 / 0.4803 / 0.2992` -> **`0.4961`** | `0.6457 / 0.6378 / 0.4803` -> **`0.7402`** | `0.7008 / 0.6929 / 0.5827` -> **`0.8425`** | `0.7323 / 0.7323 / 0.6929` -> **`0.9055`** |
| **Overall Answerable (`470`)** | `0.5468 / 0.5447 / 0.4830` -> **`0.6191`** | `0.6745 / 0.6723 / 0.6340` -> **`0.8170`** | `0.7574 / 0.7553 / 0.7128` -> **`0.9064`** | `0.8255 / 0.8149 / 0.8213` -> **`0.9532`** |

### 5.2 LoCoMo Category-Level Breakdown (`PB-LCM-02`, `n=1,533`)

| Category (`n`) | Budget `256` (`gov / bm25 / vec` -> `cm`) | Budget `512` (`gov / bm25 / vec` -> `cm`) | Budget `1024` (`gov / bm25 / vec` -> `cm`) | Budget `2048` (`gov / bm25 / vec` -> `cm`) |
|---|---|---|---|---|
| `Cat 1` (`280`) | `0.0036 / 0.0036 / 0.0214` -> `0.0071` | `0.0393 / 0.0393 / 0.0500` -> `0.0286` | `0.0607 / 0.0607 / 0.0786` -> `0.0643` | `0.0857 / 0.0643 / 0.0786` -> **`0.1357`** |
| `Cat 2` (`320`) | `0.4188 / 0.4188 / 0.2406` -> `0.2531` | `0.4969 / 0.4938 / 0.3344` -> `0.3656` | `0.5750 / 0.5719 / 0.4094` -> `0.4594` | `0.6250 / 0.5719 / 0.4125` -> `0.6094` |
| `Cat 3` (`92`) | `0.0870 / 0.0870 / 0.0761` -> `0.0652` | `0.1087 / 0.1087 / 0.1304` -> `0.1304` | `0.1413 / 0.1304 / 0.1739` -> `0.1957` | `0.2609 / 0.1304 / 0.1739` -> **`0.3043`** |
| `Cat 4` (`841`) | `0.4138 / 0.4138 / 0.2985` -> `0.3306` | `0.5125 / 0.5113 / 0.4126` -> `0.4411` | `0.5743 / 0.5684 / 0.4792` -> `0.5577` | `0.6587 / 0.5696 / 0.4792` -> **`0.6980`** |
| **Overall Cat 1–4 (`1,533`)** | **`0.3203`** / **`0.3203`** / `0.2224` -> `0.2394` | **`0.3986`** / `0.3973` / `0.3131` -> `0.3314` | **`0.4547`** / `0.4501` / `0.3731` -> `0.4253` | `0.5232` / `0.4514` / `0.3738` -> **`0.5532`** |

### 5.3 Architectural Worthiness Verdict: What the Numbers Actually Prove

1. **Where `carememory` (`eRST-GraphRAG`) Unambiguously Wins**:
   - **Hybrid RRF Retrieval on Long-Horizon & Paraphrased Dialogues**: `carememory` beats *every* Care Ledger mode across all 4 budgets on `LongMemEval-S` (**`+7.2%` to `+14.9%`** over `governed`, hitting `95.32%` @ `2048` and `96.67%` on `single-session-preference @512` where `governed` sits at `50.00%`) and across all 4 budgets on multi-hop `MAB ruler_qa2_421K` (**`+5` to `+10` pts**, hitting `90.91%` non-binary entity recall @ `2048`). Why? Neither `bm25` nor `vector` alone can bridge paraphrased user intents *and* exact rare dates/entities, whereas FTS5 + ONNX cosine fusion (`k=40` candidates, no `top_k=12` cliff) retrieves both!
   - **Cross-Modal Clinical Retrieval (`HA-02` `LongMedBench`)**: `carememory@512` solves `16/16` on `LongMedBench` (`8/8` on joint `amended + review + second` observation) where `Care Ledger` is structurally blocked at `8/16` (`0/8` on joint) by `governed`'s `heads`-excludes-observations rule.
   - **Cryptographic Governance Depth**: Per-CSU `AES-256-GCM` encryption + key destruction (`0` residual SQLite/FTS/embedding plaintext), SHA-256 `GENESIS` audit hash chain, deterministic plain-English narrator, optimistic `STALE_BASIS` write blocking, slot-collision conflict checks, and explicit `GovernanceStub` / `ConditionWitness` markers exceed Care Ledger's plain SQLite schema.
   - **Query Speed on Large Corpora (`PB-LME-02` & `PB-MAB-02/03`)**: Pre-indexed SQLite FTS5 + vectorized cosine search runs at `69–71 ms` on LongMemEval-S (`7.7×–14.8×` faster than `governed`'s `536–1,050 ms`).
2. **Where `Care Ledger` Currently Wins (`carememory v1` Regressions)**:
   - **Bitemporal As-Of Replay Inside Unified `assemble(t, x)`**: Care Ledger passes `1.0000` on `INT-SYN-01` (`before=1.0`, `late=1.0`), `48/48` on `INT-LH-01`, `160/160` on `INT-GOV-01`, and `21/21` on `INT-STR-01` (`149` tokens vs `233–500` in `carememory`). `carememory`'s separate `true_at()`/`believed_at()` APIs pass `100%`, **but unified `assemble(t, x)` fails `before` (`0.0`) and `late` (`0.0`)** because `revision.py` closes old rows in place!
   - **Short Dialogue Lexical Precision at Tight Budgets (`LoCoMo @256–1024`, `HA-02 @256`)**: Care Ledger leads `LoCoMo` at `256/512/1024` (`0.3203/0.3986/0.4547` vs `0.2394/0.3314/0.4253`) because dense MiniLM pulls semantically adjacent chit-chat turns on noisy dialogue AND `carememory` prints ~20 metadata tokens per bundle (`[BUNDLE ... valid=...]`), packing fewer turns at small budgets until `budget=2048` where `carememory` overtakes (`0.5532` vs `0.5232`, `39.8` vs `26.4` turns!).
   - **Durable Side-Effect Execution**: Care Ledger includes a crash-safe SQLite/PostgreSQL worker daemon (`claim` -> `finish` -> `outbox`, `30/30` actions in `INT-LH-01`); `carememory` is purely a governed memory layer (`N/A` on `outbox`).

---

## 6. Sourced Bug & Logic Gap Backlog (For `v2+` Iteration)

| ID | Target Architecture & Location | Symptom & Score Impact | Root Cause (Directly Observed in Code) | Planned Fix & Expected Gain |
|---|---|---|---|---|
| **`CM-BUG-01`** | `carememory`: [closure.py#L23-L33](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/closure.py#L23-L33), [revision.py#L308-L311](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/revision.py#L308-L311), [fts.py#L56-L57](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/search/fts.py#L56-L57), [embed.py#L184-L185](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/search/embed.py#L184-L185), [assemble.py#L243-L244](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L243-L244) | `INT-SYN-01` `0.50` (`before=0, late=0`), `HA-02` `temporal localization 0/8`, `INT-LH-01` `4/12, 4/24, 4/48`, `INT-GOV-01` `24/32` (`8` misses on `t=1, x=1`), `INT-STR-01` `Day 120` `observed=False`. | `write_csu` mutates `initial` in-place via `UPDATE csu SET valid_to=?, tx_to=?` (`valid_to=change, tx_to=posted`), and `valid_at(r, t, x)` checks both `t < valid_to` AND `x < tx_to`. At `t=change, x=posted-1`, `t >= valid_to` rejects `initial` (even though `amended` isn't known yet until `posted`!); at `t=change-1, x=89`, `x >= tx_to` rejects `initial` even though `t` is strictly before `amended` takes effect! | Evaluate bitemporal dominance cleanly in `valid_at` / SQL (a version is active at `(t, x)` unless a non-rejected superseding version in its `(slot / edge)` chain satisfies `valid_from <= t` AND `tx_from <= x`), preserving immutable intervals or slice history! Expected: `INT-SYN-01` `0.50 -> 1.00`, `HA-02@512` `48 -> 56/56`, `INT-LH-01` `4/48 -> 48/48`. |
| **`CM-BUG-02`** | `carememory`: [assemble.py#L309](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L309) | `INT-STR-01` fails Day 120 (`budget=512` under 32 noise) & Day 180 (`unaffected current instruction survives = False`). | `merged.sort(key=lambda b: (0 if b.pinned else 1, -b.score / max(1, b.tokens), b.root))` divides relevance by bundle token count. A governed `order + condition` bundle (~`110` tokens) gets divided by `110`, losing to 32 single-node distractors (`noise-0..31`, ~`35` tokens) that happen to score higher *per token*! | Rank unpinned merged bundles by root/member relevance `-b.score` (or `-b.score` + log-length / nuclearity bonus) instead of `-b.score / tokens`. |
| **`CM-BUG-03`** | `carememory`: [assemble.py#L160-L182](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L160-L182) & [assemble.py#L352-L354](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L352-L354) | `PB-MAB-02` `128–140 ms/Q` & `PB-MAB-03` `289–308 ms/Q` constant regardless of budget (slower than Care Ledger `vector` `18–45 ms`). | `_compute_full_history_tokens()` unconditionally iterates & AES-GCM-decrypts + regex-tokenizes **all** rows for `patient_id` (up to `3,307` docs) on *every* `assemble()` call just to populate `manifest.full_history_tokens`. | Make `include_full_history: bool = False` opt-in (or cache by `(patient_id, x, max_seq)`). Expected: `~10×` speedup on large-corpus retrieval. |
| **`CM-BUG-04`** | `carememory`: [assemble.py#L27-L60](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L27-L60) & [#L230-L234](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L230-L234) | `LoCoMo @256–1024` trails lexical `bm25`/`governed` (`0.2394` vs `0.3203` @256); `HA-02 @256` misses `ESL explanation 0/8`. | (a) Verbose ISO-8601/flag header (`[BUNDLE ...] - id (kind, nuc=N, auth=2, valid=2025-...)`) consumes ~18–22 tokens/bundle, cutting turn capacity at `budget=256`. (b) Equal dense RRF weight (`0.85/(r+10) + 0.5*cos`) outranks exact factual lexical matches when dialogue names/dates overlap cleanly. | Add compact wire mode for high-turn dialogue / increase FTS lexical weight on exact multi-term overlap. |
| **`CM-BUG-05`** | Both architectures: [assemble.py#L241-L249](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/assemble.py#L241-L249) & [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/memory.py) | **`0 / 30`** on `LongMemEval-S _abs` & **`0 / 446`** on `LoCoMo Cat 5` across *both* Care Ledger and `carememory`. | `carememory` inserts fallback `LIMIT 40` rows at score `0.01`; `Care Ledger` filters only 14 stopwords and returns top BM25 rows with no relevance threshold. Neither can return empty context on unanswerable queries when keywords match distractors. | Gate fallback rows and top-bundle admission behind a calibrated min BM25 + cosine relevance floor (`abstain_threshold`). |
| **`CM-BUG-06`** | `carememory`: [ingest/rules.py#L184-L211](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/ingest/rules.py#L184-L211), [policy.py#L92-L99](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/src/carememory/policy.py#L92-L99) | Native Phase 2 `rules`/`slm` scores `0.3333` fidelity, `0.50` access leak, `0.6667` conflict recall; `consent` is purpose-keyed without `role_name`. | `rules.py` lacks NLP patterns for `S2` exception/authorization, `S4` `"due to"` discontinuation + reaction edge, `S3` revision linking, `S5` drug slot normalization, and `S6` psychiatric keyword sensitivity; `consent` ignores optional per-role grants. | Upgrade Tier-A regex/slot normalizer + sensitivity classifier, wire local GGUF/HF SLM fallback, and support optional `consent.role_names`. |
| **`CL-BUG-01..02`** | `Care Ledger`: [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/harness/memory.py) | `HA-02` `LongMedBench joint 0/8`; `LoCoMo @2048` `bm25`/`vector` plateau at `12` docs (`0.4514` / `0.3738`). | `governed` `heads` excludes `observation` for `role="reviewer"`; `bm25`/`vector` default `top_k=12` starves short turns at `2048` tokens. | Keep unmodified in original architecture or document when comparing against `carememory v2`. |

---

## 7. Automated Test Suite Verification Record

- **`RUN-TESTS-CM-01` (`carememory` pytest suite)**:
  - Command: `$env:PYTHONPATH="carememory/src"; pytest carememory/tests -v`
  - Result: **`14 passed in 6.10s`** (`exit 0`) across [test_audit.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_audit.py) (`2`), [test_closure.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_closure.py) (`2`), [test_delete.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_delete.py) (`2`), [test_eval_e2e.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_eval_e2e.py) (`4`), [test_policy.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_policy.py) (`2`), [test_revision.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/tests/test_revision.py) (`2`).
- **`RUN-TESTS-CL-01` (Original Care Ledger non-socket unit/analysis tests)**:
  - Command: `python -m unittest discover -s tests -p "test_[ap]*.py" -v`
  - Result: **`Ran 6 tests in 8.274s — OK`** (`exit 0`) covering [test_adapter.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/tests/test_adapter.py) (`1`) and [test_public_analysis.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/tests/test_public_analysis.py) (`5`, including `test_gpu_vector_ranker_matches_cpu_and_health_comparative`).
  - **Environment Boundary Note**: Full discovery including [test_harness.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/tests/test_harness.py) instantiates `fastapi.testclient.TestClient`, which blocks inside restricted Windows sandbox runs at `asyncio.proactor_events._make_self_pipe` ([findings.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/findings.md#L107)) — excluded from sandboxed run rather than bypassed.

---

## 8. Append Protocol & Template for Future Runs (`v2+`)

> **Mandatory Checklist After Every Complete Eval Suite Run**:
> 1. Run `pytest carememory/tests -v`.
> 2. Run `python -m carememory.eval.run --dev-seeds 100 101 102 103 104 --sealed-seeds 200 201 202 203 204 --noise-scales 0 10 100 --budget 700 --output results --embed-backend auto` inside `carememory/` to regenerate `sealed_freeze.json`, `eval_summary.json`, and `eval_report.md` (`verified=True`).
> 3. Run `$env:PYTHONPATH="carememory/src"; python -m carememory.eval.orig_benches --stage all --workers 6` (writing new parity artifacts or versioned run subdirectory).
> 4. Add one row to Section 2 (Master Index) and **append** a filled block below using exact tool-observed metrics and SHA-256 digests.

```markdown
### `RUN-CM-PARITY-XX` / `RUN-CM-NATIVE-XX` — `<vX Iteration Name>` (`<YYYY-MM-DD HH:MM>`)
- **Changes Tested**: `<list BUG-IDs / commit summary>`
- **Freeze & Checksums**: `freeze_sha256=<...>`, `verified=<true|false>`, CUDA/CPU backend `<...>`
- **Exact Commands**: `<commands + durations + exit codes>`
- **Native `S1–S7` Delta (`0x/10x/100x` & `rules/slm`)**: `<table + diff vs RUN-CM-NATIVE-01>`
- **Original-Bench Parity Delta (`INT-SYN-01`, `INT-GOV-01`, `INT-LH-01`, `INT-STR-01`, `HA-02`, `PB-LME-02`, `PB-LCM-02/03`, `PB-MAB-02/03`)**: `<table + diff vs RUN-CM-PARITY-01 & RUN-CL-*>`
- **Inferences & Remaining Open Gaps**: `<what improved, any regressions, next BUG-IDs>`
- **Proof Artifacts**: `<clickable file:/// links>`
```

---

## 9. `v2` Remediation Evaluation Runs (`2026-12-10`)

### 9.1 `RUN-CM-NATIVE-02` — Sealed Native `S1–S7` & Phase-2 Extractor Recovery (`v2`)

- **Changes Tested**: Phases 1–6 remediation (`csu_slice` bitemporal splitting, role-bound `consent.role_names`, crash-safe key erasure reconciliation, relevance+MMR ranking, compact wire headers, `rules.py` extraction patterns for `S2/S3/S4/S5/S6/S7`, WAL + `operation_id` concurrency, `SOFT_RELS` + nuclearity shedding).
- **Freeze & Checksums**: `freeze_sha256=a6140647fe22b04ff4beb016691c2daadca3c11bcde13d4f0d27c0cff69da65d` (`verified=True`, `file_count=38`), `embed_backend="auto"` (`onnx:CUDAExecutionProvider` falling back cleanly to CPU in sandbox).
- **Exact Command**: `$env:PYTHONPATH="carememory/src"; python -m carememory.eval.run --dev-seeds 100 101 102 103 104 --sealed-seeds 200 201 202 203 204 --noise-scales 0 10 100 --budget 700 --output results/native_v2 --embed-backend auto` (`exit 0`, executed inside frozen `task-1965`).
- **Sealed Trajectory Fidelity (`0x / 10x / 100x` Oracle, `budget=700`)**:
  - `eRST`: **`1.0 / 1.0`** at `0x`, **`1.0 / 1.0`** at `10x`, **`1.0 / 1.0`** at `100x`.
  - `eRST_no_closure`: `1.0 / 1.0` (`0x`), `1.0 / 1.0` (`10x`), `1.0 / 1.0` (`100x`).
  - `B3_filtered_recency` & `B1_chunked_rag`: `1.0 / 1.0` across `0x/10x/100x`.
  - `B2_rolling_summary`: `1.0 / 0.6667` (`0x`, `10x`), **`0.2 / 0.0667`** (`100x`).
- **Phase-1 `oracle` vs. Phase-2 `rules` / `slm` Extraction (`10x` Noise, Sealed `[200..204]`)**:

| Mode | `eRST` Bundle / Decision | Revision Acc (`Stale`) | Conflict Recall (`Silent`) | Access Leakage (`Stub`) | Del / Aud | Rejected / Seed | Delta vs `RUN-CM-NATIVE-01` |
|---|---:|---:|---:|---:|---|---:|---|
| `oracle` | `1.0000` / `1.0000` | `1.0000` (`0.0`) | `1.0000` (`0.0`) | `0.0000` (`1.0`) | `1.0` / `1.0` | `0.0` | Parity `1.0` maintained |
| `rules` | **`1.0000`** / **`1.0000`** | **`1.0000`** (`0.0`) | **`1.0000`** (`0.0`) | **`0.0000`** (`1.0`) | `1.0` / `1.0` | `0.0` | Fidelity **`+0.6667`**, Leak **`-0.50`**, Conf **`+0.3333`**, Stub **`+1.0`** |
| `slm` | **`0.8667`** / **`0.8667`** | **`1.0000`** (`0.0`) | **`1.0000`** (`0.0`) | **`0.0000`** (`1.0`) | `1.0` / `1.0` | `0.4` | Fidelity **`+0.5334`**, Leak **`-0.50`**, Conf **`+0.3333`**, Stub **`+1.0`** |

- **Proofs**: [native_v2/eval_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/eval_report.md), [native_v2/eval_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/eval_summary.json), [native_v2/sealed_freeze.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/native_v2/sealed_freeze.json).

---

### 9.2 `RUN-CM-PARITY-02` — Full Track-A Exact-Parity Revalidation (`v2`)

- **Exact Command**: `$env:PYTHONPATH="carememory/src"; python -m carememory.eval.orig_benches --stage all --workers 6 --cache .runtime/public-memory --output-dir carememory/results/original_bench_parity_v2` (`exit 0`, internal+HA in `16.8s`, public in `904.4s` across `10,716` queries).
- **Internal & Healthcare Analogues Delta (`v1 -> v2`, plus vs Care Ledger)**:
  - **`INT-SYN-01`** ([parity_v2/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/results.json)): **`eRST = 1.0000` `[1, 1]`** across ALL 4 budgets `256/512/1024/2048` (`0` detached, `0` obsolete, `0` leaks, mean tokens `205.31 / 279.39 / 325.73 / 325.73`, latency `14.35 / 14.70 / 15.24 / 17.20 ms`) — **full recovery from `0.5000` in `v1`, matching Care Ledger `1.0000`**.
  - **`INT-GOV-01`** ([parity_v2/governance.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/governance.json)): **`access 96/96`**, **`conflict 24/24`**, **`audit 8/8`**, **`deletion 32/32`** = **`160/160` (`0` failures)** — recovered from `24/32` deletion in `v1`, matching Care Ledger `160/160`.
  - **`INT-LH-01`** ([parity_v2/long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/long-horizon.json)): Unified `assemble(t, x)` achieves **`12/12` (`6m`), `24/24` (`12m`), `48/48` (`24m`) = `84/84` (`0` temporal failures)** (`believed_at` `84/84`, `recall=True`, `governed_tokens=124/148/220` vs Care Ledger `149` tokens; recovered from `4/12, 4/24, 4/48` in `v1`). *(Note: `history_tokens` prints `0` when `include_full_history=False` default is used by unmodified `orig_benches.py`.)*
  - **`INT-STR-01`** ([parity_v2/streaming.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/streaming.json)): **`11/11` checks passed** (recovered Day 120 `assemble(86, 89)`, Day 120 `budget=512` under 32 noise, and Day 180 `r2+new-rule` from `8/11` in `v1`).
  - **`HA-02`** ([parity_v2/health_comparative.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/public-memory/analysis/health_comparative.json)):
    - `eRST@256`: **`51/56`** (`ESL 24/24`, `MedMemory 16/16` incl. `8/8` `temporal localization`, `LongMed 11/16` = `inst 8/8`, `joint 3/8`) — **`+19/56` vs `v1` (`32/56`)**, exceeding Care Ledger (`48/56`).
    - `eRST@512`: **`56/56` (`100%`)** across all 7 clinical analogue tasks (`ESL 24/24`, `MedMemory 16/16`, `LongMed 16/16`) — **`+8/56` vs both `carememory v1` (`48/56`) and Care Ledger (`48/56`)**.
    - `eRST_no_closure`: `36/56` (`@256`) and `44/56` (`@512`).
- **Public Benchmarks (`v1 -> v2`, [parity_v2/comparative_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/original_bench_parity_v2/public-memory/analysis/comparative_summary.json))**:

| Suite & Metric | `@256` `v1` -> **`v2`** (`vs CL gov`) | `@512` `v1` -> **`v2`** (`vs CL gov`) | `@1024` `v1` -> **`v2`** (`vs CL gov`) | `@2048` `v1` -> **`v2`** (`vs CL gov`) |
|---|---|---|---|---|
| **`PB-LCM-02` LoCoMo Cat 1–4** (`n=1,533`) | `0.2394` -> **`0.4279`** (`+0.1076` vs CL `0.3203`) | `0.3314` -> **`0.4984`** (`+0.0998` vs CL `0.3986`) | `0.4253` -> **`0.5806`** (`+0.1259` vs CL `0.4547`) | `0.5532` -> **`0.7078`** (`+0.1846` vs CL `0.5232`) |
| **`PB-MAB-02` `ruler_qa1_197K`** (`n=100`) | `0.71` -> **`0.83`** (`+0.15` vs CL `0.68`) | `0.83` -> **`0.93`** (`+0.09` vs CL `0.84`) | `0.90` -> **`0.98`** (`+0.05` vs CL `0.93`) | `0.96` -> **`0.99`** (`+0.03` vs CL `0.96`) |
| **`PB-MAB-03` `ruler_qa2_421K`** (`n=100`, `88` ent) | `0.49` (`55.7%`) -> **`0.55`** (**`62.5%` ent**) | `0.61` (`69.3%`) -> **`0.64`** (**`72.7%` ent**) | `0.72` (`81.8%`) -> **`0.74`** (**`84.1%` ent**) | `0.81` (`90.9%`) -> **`0.84`** (**`93.2%` ent**) |
| **`PB-LME-02` LongMemEval-S** (`n=470`) | `0.6191` -> **`0.7170`** (`+0.1702` vs CL `0.5468`) | `0.8170` -> `0.7574` (`+0.0829` vs CL `0.6745`) | `0.9064` -> `0.8213` (`+0.0639` vs CL `0.7574`) | `0.9532` -> `0.8851` (`+0.0596` vs CL `0.8255`) |
| **`PB-LME-02` `_abs` / `PB-LCM-03` Cat 5** | `0/30` / `0/446` (`empty_packets=0`) | `0/30` / `0/446` (`empty_packets=0`) | `0/30` / `0/446` (`empty_packets=0`) | `0/30` / `0/446` (`empty_packets=0`) |

- **Critical Inferences from `RUN-CM-PARITY-02`**:
  1. Compact wire rendering (`~8–10` metadata tokens) + lexical weight rebalance + MMR redundancy penalty flipped **`LoCoMo` from a `-8.1 pt` deficit at `@256` into a `+10.76 pt` to `+18.46 pt` lead over Care Ledger across ALL 4 budgets**, and boosted `PB-MAB-02` to `99%` and `PB-MAB-03` non-binary entity recall to `93.18%`.
  2. **Measured Trade-off on `LongMemEval-S`**: `LongMemEval-S @256` gained **`+9.79` pts** (`0.6191 -> 0.7170`) and `carememory v2` continues beating Care Ledger `governed` across all 4 budgets, **but `@512/@1024/@2048` traded `-5.96` to `-8.51` pts vs `v1`** (`multi-session` `@512` `0.6446 -> 0.5455`, `@2048` `0.9256 -> 0.7769`) because `MMR` downweights topically similar multi-turn sessions sharing overlapping conversation vocabulary (`E10` future multi-evidence coverage solver candidate).
  3. **Open Abstention Boundary (`CM-BUG-05`)**: On unanswerable public benchmarks (`_abs` `30`, `LoCoMo Cat 5` `446`), `empty_packets=0` persists under `orig_benches.py` flat-turn ingestion because `vec_floor=0.24` / stopword-filtered FTS matches lexical/topical overlap without explicit entity-slot absence checks (whereas clinical `EXT-DISC-01` abstained `6/6` with `0` false abstentions).

---

### 9.3 `RUN-CM-ABLATION-02` — Track B 2×2 Discourse Ablation, `B4`/`B5` & Public Telemetry

- **Exact Command**: `$env:PYTHONPATH="carememory/src"; python -m carememory.eval.track_b_eval --output-dir carememory/results/track_b_v2` (`exit 0`).
- **Proof**: [track_b_summary.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/track_b_v2/track_b_summary.json).
- **2×2 Discourse & Nuclearity Matrix (`EXT-DISC-01`, `n=20` unseen patients, indirect rationale + tight safety budget)**:
  - `Control_HardOnly (soft=F, nuc=F)`: `rationale_recall = 0.35`, `tight_safety_survival = 1.00`, `g1_pass = 1.00`, `leaks_and_stubs = 0`.
  - `Disc_SoftNoShed (soft=T, nuc=F)`: `rationale_recall = 1.00`, `tight_safety_survival = 0.60`, `g1_pass = 1.00`, `leaks_and_stubs = 0`.
  - `Disc_NoSoftShed (soft=F, nuc=T)`: `rationale_recall = 0.35`, `tight_safety_survival = 1.00`, `g1_pass = 1.00`, `leaks_and_stubs = 0`.
  - **`Disc_Full_eRST (soft=T, nuc=T)`**: **`rationale_recall = 1.00`**, **`tight_safety_survival = 1.00`**, **`g1_pass = 1.00`**, **`leaks_and_stubs = 0`**.
  - **Fair Comparators**: `B4_temporal_sql` (`0.80` recall, `1.00` tight survival), `B5_hybrid_rrf` (`0.35` recall, `1.00` tight survival).
  - **Paired Statistical Significance**:
    - `Disc_Full_eRST` vs `Control_HardOnly` (`rationale_recall`): McNemar exact `n01=13, n10=0`, **`p = 0.000244`**.
    - `Disc_Full_eRST` vs `Disc_SoftNoShed` (`tight_safety_survival`): McNemar exact `n01=8, n10=0`, **`p = 0.007812`**.
    - `Disc_Full_eRST` vs `B5_hybrid_rrf` (`rationale_recall`): diff `0.65`, bootstrap 95% CI **`[0.45, 0.85]`**, sign-test `p = 0.000244`.
- **Deep Revisions & Clinical Abstention (`track_b_v2`)**:
  - Multi-depth retrospective revisions (`depth = 3..8`): **`33/33` (`100%`)** bitemporal before-late accuracy.
  - Clinical abstention (`EXT-DISC-01`): **`6/6`** correct unanswerable abstentions (`status="no_relevant_evidence"`), **`0/6`** false abstentions on answerables.
- **Public Track-B Schema Coverage & E11 Telemetry**:
  - `accurate.parquet` schema-aware adapter covered **`22/22` rows (`2,000` QA represented)**; however, sample prose rows `7–9` (`eventqa_65536`) chunked to `1` single chunk (`chunks=1` because novel text uses single `\n` breaks rather than blank `\n\n` lines -> `0.0` containment at 512/2048; tracked as a prose splitter improvement).
  - `longmemeval_gt200_truncation_check` (`n=22`): both `query` full and `question[:200]` got `0/22` @ 512 (many `gt200` items are `single-session-assistant` or require larger budget).
  - `E11` latency & memory telemetry (`include_full_history=False` default vs `True`): **`P50 = 754.07 / P95 = 790.55 ms`** vs **`878.92 / 1310.46 ms`**, peak traced Python heap **`105.29 MB`**. *(Note `hf_to_regex_token_ratio_mean` was `null` in telemetry output.)*

---

### 9.4 `RUN-EXT-LH-02` — Post-Remediation Extreme Extended Horizon (`5y -> 10y -> 15y`)

- **Exact Command**: `$env:PYTHONPATH="carememory/src"; python -m carememory.eval.extreme_horizon --years 5 10 15 --embed-backend auto --checkpoint-stride 1 --output-dir carememory/results/extreme_horizon_v2` (`exit 0`).
- **Proofs**: [extreme_horizon_v2/extreme-long-horizon.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/extreme_horizon_v2/extreme-long-horizon.json), [extreme_horizon_v2/extreme_horizon_report.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/carememory/results/extreme_horizon_v2/extreme_horizon_report.md).
- **`EXT-LH-CLINICAL-01` (`5y / 10y / 15y`, `budget=700`)**:
  - **`multi_epoch_asm = 4/4`** across ALL 3 horizons (`1,825d / 3,650d / 5,475d`) — **100% recovery from `2/4` in `RUN-EXT-LH-01`**!
  - `believed_at = 3/3`, `nsaid_safety_end_ok = True` (`eRST / no_closure`), `acei_breach HOLD = True` (`697` tok), while `B3 / B1 / B2` fail **every horizon (`False`)**; deletion (`True`) & consent revocation (`True`) preserved.
- **`EXT-LH-01` (`60m / 120m / 180m`, `budget=800`)**:
  - `believed_at = 120/120, 240/240, 360/360`, `day0_recall_verified = True`, `audit_verified = True`, governed tokens **`320 / 560 / 800`** vs full history **`8,377 / 16,657 / 24,937`** (`compression_ratio = 0.0382 / 0.0336 / 0.0321`), query latency **`15.83 / 26.15 / 38.85 ms`** (**`5.0×–11.9×` faster** than `v1`'s `188–195 ms` after `CM-BUG-03` fix!).
  - **Honest Open Gap**: Campaign mirror `assemble_target_passed` improved only slightly from `2/120, 2/240, 2/360` (`v1`) to **`5/120, 5/240, 5/360`** (`v2`) vs `Care Ledger`'s **`120/120, 240/240, 360/360`** (`149` tok), because in single-slot 60–180-month supersession chains without explicit `general` edge-reset metadata on every intermediate month, candidate retrieval + inherited chain edges crowd historical monthly targets past `budget=800`.



---

## 10. `v3` Remediation Evaluation Runs (`2026-12-11`)

- **Run Record**: [Input hashes and environment](../carememory/results/v3_campaign_2026-12-10/inputs.json) — [Coverage, retries and artifact hashes](../carememory/results/v3_campaign_2026-12-10/completion.json) — [Detailed tables and paired comparisons](../carememory/results/v3_campaign_2026-12-10/detailed_ledger_export.md).
- **Test Verification**: CareMemory **`43/43`** and Care Ledger **`16/16`**. [CareMemory log](../carememory/results/v3_campaign_2026-12-10/carememory_tests.log) — [Care Ledger log](../carememory/results/v3_campaign_2026-12-10/careledger-full-tests.log).

### 10.1 `RUN-CM-NATIVE-03` — Native `S1–S7` Regression and Extraction

- **Command Record**: [v3 native](../carememory/results/v3_campaign_2026-12-10/v3_native.stage.json) — [matched v2 replay](../carememory/results/v3_campaign_2026-12-10/v2_native.stage.json). Dev seeds `100–104`, sealed-run regression seeds `200–204`, noise `0x/10x/100x`, budget `700`.
- **Freeze**: `49d91b356cd16a12b5126043bdfbca532c5bec90859ad033f0a1f8a412ef99e2`, post-run verification passed.
- **Extractor Delta**: Decision accuracy remained `1.0000` (oracle), `1.0000` (rules) and `0.8667` (simulated SLM). The SLM arm is the legacy rules-based simulation. [Native scores and confidence intervals](../carememory/results/v3_campaign_2026-12-10/v3/native/eval_summary.json).

### 10.2 `RUN-CM-PARITY-03` — Track A Exact-Parity and Matched Controls

- **Command Record**: [Six-worker v3 parity](../carememory/results/v3_campaign_2026-12-10/v3_parity.stage.json) — [matched v2 replay](../carememory/results/v3_campaign_2026-12-10/v2_parity.stage.json). The public run retained the historical four budgets and scoring. Uncapped BM25 and flat hybrid added two matched control arms.
- **Internal Results**: `INT-SYN-01` **`64/64`** at each budget, `INT-GOV-01` **`160/160`**, `INT-LH-01` **`84/84`**, `INT-STR-01` **`11/11`**, and `HA-02` **`51/56 @256`** and **`56/56 @512`**. All matched v2. Care Ledger's `21/21` streaming score includes worker checks.

| Public suite @2,048 | Care Ledger | v1 | v2 and replay | v3 | Uncapped BM25 |
|---|---:|---:|---:|---:|---:|
| LoCoMo Cat 1–4 | 802/1,533 | 848/1,533 | 1,085/1,533 | 1,085/1,533 | 939/1,533 |
| LongMemEval-S answerable | 388/470 | 448/470 | 416/470 | 416/470 | 396/470 |
| MAB `qa1` | 96/100 | 96/100 | 99/100 | 99/100 | 97/100 |
| MAB `qa2` | 73/100 | 81/100 | 84/100 | 84/100 | 78/100 |

- **Inference**: All **`10,716`** v3 outcomes match both v2 references and the flat hybrid control at the case, metric and budget level. This flat-ingestion setup showed no measured discourse gain. Uncapped BM25 led v3 on LoCoMo at 256 and 512 tokens (`719` vs `656` and `815` vs `764` hits). Legacy empty-packet abstention remains `0/30` and `0/446` at every budget.
- **Proofs**: [All budgets and controls](../carememory/results/v3_campaign_2026-12-10/public_score_audit.json) — [32,148 public trial rows and evidence IDs](../carememory/results/v3_campaign_2026-12-10/v3/parity/public-memory/analysis/comparative_evidence.jsonl).

### 10.3 `RUN-CM-ABLATION-03` — Track B, Prose Chunking and Reader Pilot

- **Command Record**: [First Track B attempt](../carememory/results/v3_campaign_2026-12-10/v3_track_b.stage.json) — [successful retry commands and output hashes](../carememory/results/v3_campaign_2026-12-10/completion.json). The completed retry used CUDA with heap profiling disabled. Compare score outcomes and treat timing as descriptive.
- **Discourse Ablation (`n=20`)**: Full eRST retained **`1.00`** rationale recall and **`1.00`** tight-budget safety survival. Hard-only and B5 recall were `0.35`, B4 recall was `0.80`, and soft expansion without shedding had `0.60` survival. The paired tests and exact outputs are in the [Track B artifact](../carememory/results/v3_campaign_2026-12-10/track_b_retry/track_b_summary.json).
- **Public Telemetry**: **`2,000`** questions across **`22`** rows reconciled. The mean HF-to-regex token ratio was **`1.4938`** across **`2,000`** samples. Prose chunking fixed the oversized input. EventQA full-string containment remained **`0/1,500 @512`** and **`1/1,500 @2,048`**.
- **Reader Pilot**: Each arm scored **`6/8`** on answerables and **`0/4`** on explicit abstention. Three responses cited notes documenting missing facts. The ranking variants tied on authored development cases and the existing policy was retained. [Model hashes, citations and case scores](../carememory/results/v3_campaign_2026-12-10/workflow_retry.json).

### 10.4 `RUN-EXT-LH-03` — Long Supersession Chains

- **Changes Tested**: Suppress vector-only conditions associated solely with superseded records at the query snapshot. Retain direct lexical retrieval and active hard dependencies.
- **Command Record**: [v3 horizon](../carememory/results/v3_campaign_2026-12-10/v3_horizon.stage.json) — [v2 replay recovery](../carememory/results/v3_campaign_2026-12-10/recovery_records.json). Stride `1`, budgets `800` (campaign) and `700` (clinical).

| Horizon | Care Ledger temporal checks | v2 replay target | v3 target | v3 exact packet |
|---|---:|---:|---:|---:|
| 5 years | 120/120 | 5/120 | 120/120 | 59/120 |
| 10 years | 240/240 | 5/240 | 240/240 | 119/240 |
| 15 years | 360/360 | 5/360 | 360/360 | 179/360 |

- **Inference**: V3 recovered the correct plan and governing rule at **`720/720`** checkpoints. Exact packets remained **`357/720`**, with additional recall and handoff context accounting for observed extra records. The clinical multi-epoch score remained **`4/4`** at each horizon. [v3 checkpoint records](../carememory/results/v3_campaign_2026-12-10/v3/horizon/extreme-long-horizon.json) — [v2 replay](../carememory/results/v3_campaign_2026-12-10/v2_horizon_retry/extreme-long-horizon.json).
- **Open Gaps**: `CM-BUG-05` conversational abstention, `E10` multi-session recovery versus v1, and EventQA answer containment remain open. The campaign uses historical benchmarks and authored synthetic probes. Independently authored holdout performance and clinical transfer remain unmeasured.

### 10.5 `RUN-CM-ABSTENTION-03A` - Missing-Fact Reader Follow-Up (2026-12-11)

- **Change Tested**: An experimental reader format separates a quoted answer from a quote documenting a missing fact. A regression test confirms that a note can answer whether a value was recorded while leaving the value itself unresolved.
- **Result**: The first local model run and the simplified-instruction retry each returned invalid output on all eight model calls. Each arm scored 0/8 on answerables and 0/4 on intentional abstention. The experiment reused the v3 pilot cases for diagnosis and increased the generation limit from 120 to 256 tokens for the extended format.
- **Disposition**: Keep missing-fact classification opt-in. The existing reader remains the default. CM-BUG-05 stays open. [First attempt](../carememory/results/v3_abstention_followup/workflow.json) and [retry](../carememory/results/v3_abstention_followup/workflow_retry.json).
