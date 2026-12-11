# Repository Findings: Care Ledger (`ChronicDiseaseHarness`)

This document records what we understood from exploring and analyzing the Care Ledger repository: its problem scope, architecture, relational state machines, access-governance model, internal evaluation suite, external public-benchmark adapters, and structural trade-offs.

---

## 1. Purpose and Design Boundary

Care Ledger is a local, deterministic research harness for **governed longitudinal memory in multi-agent chronic-care coordination** ([README.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/README.md), [Problem Statement](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/Problem%20Statement_%20Governed%20Longitudinal%20Memory%20for%20Multi-Agent%20Chronic-Care%20Coordination.md)). Its core thesis is that longitudinal care failures arise not merely from missing facts, but from **fact–constraint separation** (an instruction retrieved without its governing condition or exception), **stale revisions** resurfacing as current, **undetected cross-agent conflicts**, and **unscoped disclosure**.

The repository targets seven properties (`P1`–`P7`) under strict scope boundaries:
- **Included (`P1`–`P7`)**: Trajectory fidelity (`P1`), bitemporal revision handling (`P2`), purpose-scoped differentiated access (`P3`), conflict visibility (`P4`), targeted restriction/deletion without corrupting revision history (`P5`), attributable audit receipts (`P6`), and bounded token-budget compression (`P7`).
- **Explicitly excluded**: Regulatory certification (patterns only, not DPDPA/HIPAA compliance proof), autonomous clinical diagnosis/treatment recommendations, and real or de-identified EHR/patient data (synthetic data only for core system evaluation).

---

## 2. Core Architecture and Data Model

```mermaid
flowchart LR
  UI["React UI (frontend/src/main.tsx)"] --> API["FastAPI Service (harness/api.py)"]
  API --> AUTH["HMAC Role/Patient Tokens (harness/auth.py)"]
  API --> MEM["Bitemporal Memory & Context Assembly (harness/memory.py)"]
  MEM --> DB["SQLite / PostgreSQL (harness/db.py, migrations/)"]
  MEM --> AUD["Audit Receipts & Delivery Checkpoints"]
  CLK["Simulated Clock (day)"] --> WRK["Durable Lease Worker (harness/worker.py)"]
  WRK --> MEM
  WRK --> OUT["Simulated Outbox"]
  SEL["Optional Loopback Selector (harness/adapter.py)"] -.-> API
```

### 2.1 Relational Schema (`harness/db.py` & `migrations/versions/`)
Nine tables store the patient record across four Alembic migrations ([0001_initial.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/migrations/versions/0001_initial.py) through [0004_deliveries.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/migrations/versions/0004_deliveries.py)):
1. `patients`: simulation clock (`day`, integer starting at `0`, monotonically non-decreasing).
2. `grants`: per-patient, per-role boolean `enabled` flag and monotonically incremented `version` (`v1/grant-N`).
3. `assertions`: core event rows (`kind`, `category`, `actor`, `effective`, `recorded`, `body`, `target`, `guard`, `visibility`, `fingerprint`, `blocking`, `expires`). Indexed by `ix_patient_temporal(patient, effective, recorded)` and (on PostgreSQL) a partial GIN full-text index `ix_visible_text` where `visibility = 'available'` ([0003_search.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/migrations/versions/0003_search.py)).
4. `qualifiers`: additional governing edges linking an `instruction` to `evidence` with `relation` (`requires` or `temporary-exception`) and `until_day` ([0002_qualifiers.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/migrations/versions/0002_qualifiers.py)).
5. `tasks`: follow-up work triggered by an `instruction` (`trigger_id`, `due`, `state`, `reason`, `attempts`, `lease`).
6. `conflicts`: open/resolved discrepancies keyed as `reported~current`.
7. `outbox`: at-most-once simulated side-effect rows committed in the same transaction as task completion.
8. `audit`: attributable decision receipts (`actor`, `purpose`, `operation`, `reason`, `refs`, `day`, `policy`, `at`).
9. `agent_deliveries`: checkpoints tracking the latest instruction version delivered to each `(patient, role, lineage)` on live governed reads ([0004_deliveries.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/migrations/versions/0004_deliveries.py)).

Per-patient write serialization is enforced in `transaction()` ([harness/db.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/db.py#L112-L125)) using `BEGIN IMMEDIATE` on SQLite and `pg_advisory_xact_lock(hashtext(:patient))` on PostgreSQL.

### 2.2 Bitemporal Validity, Revisions, and Governance (`harness/memory.py`, `harness/types.py`)
- **Three time axes**:
  1. `effective`: clinical/applicability day (`effective <= now` at ingestion).
  2. `recorded` (known day): simulation day the assertion entered the ledger. Queries accept `(effective, known)` cutoffs (`max(effective, known) <= now`), allowing counterfactual replay of what was believed *before* a late-arriving backdated correction arrived.
  3. Wall-clock `lease`: worker claim expiry (`wall + 20` seconds) for crash recovery ([harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py#L524-L543)).
- **Role access matrix (`ROLES` and `WRITE` in [harness/types.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/types.py#L4-L18))**:
  - `triage` (`intake`): reads `{report, schedule}`, writes `{report}`.
  - `monitoring` (`monitor`): reads `{observation, condition}`, writes `{observation, condition}`.
  - `coordination` (`follow-up`): reads `{schedule, condition}`, writes `{}` (read-only consumer + worker execution role).
  - `reviewer` (`review`): reads `{report, schedule, observation, condition, sensitive}`, writes `{instruction, report, condition, observation}`.
  - Only `reviewer` can read `/audit`, manage grants/retention, advance the clock, resolve conflicts, run `/compare`, or mint preview tokens ([harness/api.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/api.py#L179-L305)).
- **Revision & conflict semantics (`ingest()` in [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py#L182-L302))**:
  - A valid `instruction` targeting a current head creates a new head and cancels any `waiting` predecessor tasks immediately (`instruction superseded`).
  - An incoming `instruction` targeting a superseded head or bearing `effective < snap[target]["effective"]` is downgraded to `kind="proposal"` and opens a `conflicts` row against the current successor.
  - A `report` quoting an obsolete instruction opens a conflict against the chain's current head; a later `instruction` superseding a quoted version also surfaces conflicts against existing reports quoting that version.
- **Tombstone-preserving deletion (`forget()` in [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py#L491-L511))**:
  - `restrict` sets `visibility="restricted"`.
  - `delete` sets `visibility="deleted"` and wipes `body=""`, `fingerprint=""`, `blocking=False`, cascading to quoting `report`s while keeping structural ID/target lineage intact so deleted current heads cannot revive older superseded instructions.

### 2.3 Context Assembly & Retrieval Modes (`assemble()` in [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py#L407-L488))
`assemble()` ranks role-visible assertions (`visible`) and packs evidence into a deterministic serialized-JSON token counter (`tokens()`, counting `\w+|[^\w\s]`):
- **`governed`**: Uses Okapi BM25 ranking over `visible`, filters candidates via `topic_matches` (in `mode="topic"`, matching any non-stopword query word against `body` or its governing refs), restricts top-level candidates to `heads` (current `instruction` heads, plus `observation` for `monitoring` and untargeted `report` for `triage`), attaches full dependency bundles (`guard` + `qualifiers`), and **withholds the entire bundle** if any required dependency is unreadable/deleted (`incomplete bundles`) or pushes total tokens past `budget` (`over-budget bundles`).
- **`ablation`**: Keeps `heads` and `topic_matches` filtering, but omits mandatory dependency attachment (`guard` and `qualifiers`).
- **`bm25`**: Takes `candidates[:top_k]` (`top_k=12` default) from BM25 without `topic_matches` or `heads` restrictions, packing whole single items up to `budget`.
- **`vector`**: Same as `bm25`, replacing BM25 ranking with exact cosine similarity via `VectorRanker` ([harness/vector.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/vector.py), checksum-verified `all-MiniLM-L6-v2` ONNX on CPU, `max_length=256`, attention-mask mean pooling, L2 normalized).
- **`history`**: Returns all role-visible items ignoring `budget`.

---

## 3. State Machine & Operational Audit Findings

Direct inspection of [docs/state-machines.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/docs/state-machines.md), [harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py), and [scripts/state_transition_probes.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/scripts/state_transition_probes.py) highlights four important system behaviors:
1. **Durable Worker Revalidation (`claim()` + `finish()`)**: Claiming a due task sets a 20s lease (`attempts += 1`); `finish()` runs in a second transaction and re-verifies grant enablement, current head status, governing conditions, active `temporary-exception` windows (`now <= until_day`), and open conflicts before emitting an `outbox` row.
2. **Verified Boundary Edge Cases (`evidence/state-transitions.json`)**:
   - An expired but unreclaimed lease (`attempt=1`) can still execute/cancel if `finish()` runs before another worker claims `attempt=2`.
   - Repeated conflict resolution (`POST /conflicts/{report}/resolve`) unconditionally requeues `waiting` tasks for that `trigger_id` to `pending`, even if waiting for `governing evidence requires review`.
   - Deleting a quoted report leaves its open conflict unresolvable (`409 Conflict` on resolve) while keeping the associated instruction's task in `waiting` (`unresolved discrepancy`).
3. **Optional Model Boundary ([harness/adapter.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/adapter.py))**: `select_evidence` enforces loopback-only endpoints, requires schema-valid `evidence_ids`, rejects unknown/non-instruction IDs, and deterministically restores `governed_by` and `qualifiers`. However, it has only been verified with a mock HTTP transport ([tests/test_adapter.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/tests/test_adapter.py)), not with live generative natural-language extraction/reasoning (`Track B` in [docs/workflow-review.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/docs/workflow-review.md)).
4. **Frontend Race Candidate ([frontend/src/main.tsx](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/frontend/src/main.tsx#L95-L137))**: A single `working` boolean gates UI requests without request generation tokens or cancellation, noted in [docs/state-machines.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/docs/state-machines.md#L49) as a source-level race candidate.

---

## 4. What We Understood About the Evaluation Design (Internal vs. Public)

### 4.1 Internal Synthetic Suite ([harness/evaluate.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/evaluate.py), [docs/evaluation.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/docs/evaluation.md))
- **Strengths**: Clean paired evaluation across 8 held-out seeds (`100`–`107`), 2 templates (`transport`, `handover`), 2 distractor volumes (`12`, `48`), 4 bitemporal questions (`before`, `late`, `corrected`, `current`), and 4 budgets (`256`–`2048`), complemented by governance probes ([harness/governance_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/governance_eval.py)), 6/12/24-month campaigns ([harness/campaign.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/campaign.py)), an authored 180-day streaming replay ([harness/streaming_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/streaming_eval.py)), and browser checks ([scripts/browser_smoke.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/scripts/browser_smoke.py)).
- **Key Self-Evaluated Reality Check**:
  - While `governed` beats `bm25`, `ablation`, and `vector` (`64/64` at `139.5` mean tokens vs `4/64` at 256 tokens for BM25/MiniLM and `0/64` for `ablation`), the `temporal_join` relational SQL control ([harness/temporal_reference.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/temporal_reference.py)) **exactly matches `governed`** across all 256 held-out queries/budgets (`64/64`, `139.5` tokens).
  - Because `synthetic-v1` reuses tightly parameterized sentence templates, the vector comparator only required embedding **19 unique strings** across the entire 1,280-run experiment ([evidence/vector/results.json](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/evidence/vector/results.json#L345)).

### 4.2 External Public Benchmark Adapter ([scripts/public_memory_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/scripts/public_memory_eval.py), [docs/external-benchmarks.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/docs/external-benchmarks.md))
The repository includes an offline-cached, SHA-256-verified adapter over three public datasets in `.runtime/public-memory/` (`longmemeval_s_cleaned.json`, `locomo10.json`, `accurate.parquet`) plus locally authored healthcare analogues ([scripts/health_protocol_eval.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/scripts/health_protocol_eval.py)). Our analysis uncovered six critical structural characteristics of this integration:
1. **No Answer Decoder**: All public benchmark runs score **evidence packet containment** (`all_gold_evidence`, `gold_string_in_evidence`, or `empty_packet_on_unanswerable`), NOT end-to-end QA answer accuracy.
2. **Flattened Snapshot Ingestion**: Dialogue turns and documents are ingested as `kind="observation"`, `category="observation"`, `actor="monitoring"`, `effective=0`, `recorded=0`, split at 3,500 characters without overlap. Session timestamps (`haystack_dates` in LongMemEval-S; `session_N_date_time` in LoCoMo), speaker/revision links, and clinical guards are not ingested, meaning the harness's core bitemporal, revision, and dependency machinery is inactive during public-benchmark runs.
3. **Permissive `topic_matches` Causes Zero Abstention (`0/30` on LongMemEval-S `_abs`)**: `topic_matches` ([harness/memory.py](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th Sem)/Projects/ChronicDiseaseHarness/careledger/harness/memory.py#L124-L156)) strips only 14 stopwords (`a, an, the, to, for, is, in, of, what, was, when, my, and, how`). Words like `did`, `do`, `name`, `long`, `time`, `last`, `where` match arbitrary distractor turns, and `governed` has no BM25 score or term-coverage abstention threshold—so unanswerable queries fill the packet instead of abstaining.
4. **200-Character Query Cap (`Query.text`)**: Questions longer than 200 characters are silently truncated (`question[:200]`) in `public_memory_eval.py`. In LongMemEval-S, 22 of 500 questions exceed 200 characters (19 `single-session-assistant`, 3 `temporal-reasoning`).
5. **Single-Budget & Single-Method Coverage Prior to Analysis**: `public_memory_eval.py` evaluated only `governed` at `budget=512`, and broke out of `accurate.parquet` after row 0 (`ruler_qa1_197K`), leaving the remaining 21 rows (including `ruler_qa2_421K` multi-hop QA, `eventqa_*`, and `longmemeval_s*`) and baseline comparisons (`bm25`, `vector`) unmeasured on the public datasets.
6. **Health Analogue `heads` Constraint**: In `health_protocol_eval.py`, the 8 `LongMedBench` joint-retrieval failures (`0/8` on `"cross-visit instruction and visit observation"`) stem directly from `assemble()`'s `heads` rule: for `role="reviewer"`, `heads` includes only current `instruction` chains and excludes `observation` records as top-level candidates, even though `reviewer` has read authorization for `observation`.

### 4.3 Runtime / Test Environment Notes
- On this Windows host, `C:\Users\bhavv\AppData\Roaming\Python\Python312\site-packages\tests` shadows the local `tests/` directory unless invoked via `python -m unittest discover -s tests`.
- In restricted sandboxed runs without loopback socket privileges, `fastapi.testclient.TestClient` blocks in `asyncio.proactor_events._make_self_pipe` (`socket._fallback_socketpair`), whereas direct SQLite/in-process evaluations (`harness.evaluate`, `scripts.public_memory_eval`, `scripts.health_protocol_eval`, and `scripts.analyze_public_benchmarks`) execute cleanly offline.

---

## 5. Experimental Ledger Reference

For all indexed internal benchmarks (`INT-*`), team-authored healthcare analogues (`HA-01`, `HA-02`), external baseline audits (`PB-*-01`, `PB-MAB-AUDIT`), and full 32,148-trial CUDA GPU comparative sweeps (`PB-LME-02`, `PB-LCM-02`, `PB-LCM-03`, `PB-MAB-02`, `PB-MAB-03`), see [results.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/careledger/results.md).
