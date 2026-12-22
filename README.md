# Long Horizon Agentic Harness for Chronic Care

A local-only governed memory harness for multiple agents coordinating one patient's care across visits. The research uses synthetic data. Multi-patient management and multi-tenancy are out of scope.

The CareMemory demo uses one patient per installation. For other local entry points, configure `MemoryGateway(..., single_patient_id=patient_id)` and keep that database dedicated to the configured patient. The gateway rejects requests for another patient and refuses to open a store with conflicting patient records. [Single-patient boundary tests](carememory/tests/test_single_patient_scope.py)

Imagine a synthetic patient whose scheduled transport instruction (`initial`) carries a mandatory safety check (`review`). Days later, an update arrives late: an amended instruction (`amended`) was actually supposed to take effect earlier (`change`), even though nobody recorded it until day `posted`. When a care agent reopens the case later, it must know what applies now, reconstruct what the team reasonably believed on the day before the update arrived, check whether the caller's role is permitted to view restricted notes, and carry follow-up work forward safely.

The [local research preview](chronic_preview/) prepares a source-linked visit brief without a language model. Three workers handle intake, retrieve permitted records and check each proposed reading against the source. A local client can also request the same checks through the Model Context Protocol (MCP). Follow-up actions remain simulated.

**Use synthetic data only.** The preview has no clinical validation, emergency monitoring or authority to change treatment.

---

## How the harness is meant to work

The transport example illustrates the checks a follow-up needs. The memory engines, simulated worker and read-only tools are tested separately.

```text
[1] Record what changed        [Implemented] -> store amended with effective date change and recorded date posted
[2] Reconstruct history        [Evaluated]   -> resolve what applied on day t given knowledge on day x
[3] Assemble permitted packet  [Evaluated]   -> attach mandatory checks and withhold restricted evidence
[4] Decide next step           [Simulated]   -> recheck access, active revision, blocking conditions and conflicts
[5] Call a permitted tool      [Read-only]   -> request a scoped visit field or its evidence through MCP
[6] Record the outcome         [Simulated]   -> reconcile a local receipt before retrying a follow-up
```

Stages `[1]`–`[3]` cover the two memory implementations below. For stages `[4]` and `[6]`, [Care Ledger’s worker](careledger/harness/worker.py) checks the current instruction before recording a simulated follow-up. The preview’s separate [receipt simulation](chronic_preview/outbox/) tests recovery after a crash. If it cannot confirm whether a send occurred, it leaves the outcome as `UNKNOWN_EFFECT` for review.

Stage `[5]` works today for **visit preparation**. The [worker team](chronic_preview/workers/) runs in one process. Intake keeps the patient's report separate from documented facts. The visit worker reads the requested fields, and the validator reads them again under current permissions. The [tool registry](chronic_preview/registry/) exposes six read-only tools over [MCP stdio](chronic_preview/stdio/). A temporary [loopback HTTP test](preview_tests/loopback/test_http.py) exercises the same dispatcher.

**Try the synthetic visit.** From the repository root in PowerShell, with Python 3.11+ and the [CareMemory dependencies](carememory/pyproject.toml) installed, run

```powershell
$env:PYTHONPATH = (Resolve-Path carememory/src).Path
python -m chronic_preview
python -m chronic_preview --connections
python -m chronic_preview --day4
```

The first command returns a `PARTIAL` brief. It attributes “I felt dizzy” to the patient and cites `BP: 118/76 mmHg` from `v1/bp1`. It leaves arrival time, pulse and separate documentation of dizziness unresolved. The [fixture](chronic_preview/demo/) includes a discharge time and another visit's pulse, neither of which answers the question.

The second command shows three **synthetic connection profiles**. The [connector guide](connectors/README.md) covers Android Health Connect, iOS HealthKit, manual JSON review and three optional MCP reads for device fixtures. The desktop demo does not scan for phones or sync live health data.

The third command runs the [Day 4 scenario](docs/preview/DAY4.md). It calculates a personal baseline, reviews a fictional plan and checks a reminder twice. One local receipt is recorded. The goal review stays pending until a person confirms the outcome. An unconfirmed medication occurrence means there is no report of intake.

---

## What we built first: governed memory

Governed memory comes first because a tool can fire cleanly and still act on a superseded rule, an expired exception, or an unguarded instruction. Three questions guide the design.

- **What applied on a date versus what the system knew on that date (bitemporal history).** Separating real-world effect (`valid_from`/`to`) from knowledge arrival (`tx_from`/`to`) keeps `amended` authoritative after `posted` while preserving `initial` when querying day `change` as of `posted - 1`.
- **Finding a note versus keeping its rules attached (dependency closure).** Isolated passage ranking drops `review`. Both implementations bind instructions with mandatory conditions and exceptions into one atomic bundle, withholding dependents rather than emitting unguarded orders.
- **What exists in storage versus what this role may see (governed access and erasure).** In the evaluated tests, Care Ledger withholds any instruction whose guard is hidden or over budget (`insufficient` status plus receipt), while CareMemory blocks sensitive-governor dependents or emits non-sensitive stubs for restricted or erased links without exposing hidden payloads.

We benchmark two local-only implementations inside this harness. **Care Ledger** ([`careledger/`](careledger/)) stores typed clinical events in local SQLite or PostgreSQL, joins parent/guard chains with BM25 ranking alongside a simulated `outbox` worker, and anchors our structured baseline. **CareMemory / eRST-inspired retrieval** ([`carememory/`](carememory/)) stores per-record `AES-256-GCM` encrypted payloads in SQLite with key shredding and hybrid FTS5 + local ONNX cosine search over a dependency graph. The preview uses CareMemory as its record store and a local hashed embedding for the demo. Care Ledger remains a separate comparator.

[Reviewed imports](chronic_preview/ingestion/) preserve original values, units, timestamps and source references. The [vault](chronic_preview/vault/) writes through CareMemory. [Reconciliation](chronic_preview/reconciliation/) advances the source cursor with the batch and withholds totals when activity intervals overlap without confirmed equivalence. Payload encryption leaves database metadata and key storage outside the protection of a fully encrypted vault.

---

## The evidence

**Preview regression tests.** The [recorded local run](docs/preview/B16.txt) passed **236/236 tests** across the preview (128), CareMemory (92) and Care Ledger (16). The suite includes [consent changes during delivery](preview_tests/test_delivery.py), [interrupted sends and stale workers](preview_tests/recovery/) and [MCP reads against synthetic device records](preview_tests/stdio/test_devices.py). These checks establish behavior on the tested fixtures. They do not measure clinical outcomes or live device compatibility.

**Later memory runs.** The [V3.1 continuation](docs/V3_1_CONTINUATION_RESULTS.md#fresh-gates-on-the-continued-implementation) recovered **64/64** structured history cases at each of four budgets, **84/84** longitudinal checks and **11/11** streaming checks. Across the longer histories it retrieved the required evidence at **720/720** checkpoints, but only **357/720** packets contained exactly the expected evidence. Extra records still consumed context.

On the [V3 public retrieval runs](docs/V3_RESULTS.md), the same nominal 2,048-token budget recovered all required sessions for **416/470** LongMemEval-S questions and all required turns for **1,085/1,533** LoCoMo questions. Compared with V1, that was 32 fewer successful LongMemEval-S cases and 237 more successful LoCoMo cases.

**Original comparison.** The figure, trace and table below preserve the V1 baseline. At a nominal `2,048`-token cap, CareMemory V1 recovered all required LongMemEval-S sessions for **448/470** questions against **388/470** for Care Ledger. The same V1 implementation passed only **32/64** internal history cases.

![Comparison of public LongMemEval-S session retrieval across token caps and internal INT-SYN-01 historical correctness with closure detachment rates.](docs/assets/fig_lead_evidence.png)
*Parity runs `RUN-CM-PARITY-01` vs `RUN-CL-*` (zero LLM answer-generation calls). Panel A scores all gold sessions contained on `LongMemEval-S` (`n = 470`); Panel B scores synthetic bitemporal packets and guard detachment on `INT-SYN-01 @ 256` (`n = 64`), showing why missing closure causes rule detachment (`39.1%–100.0%`) while in-place closing drops CareMemory to `32/64` (`0/32` pre-revision).*

The V1 failure appears in a concrete trace (`seed = 100`, `transport`, `noise = 12`, `late`, `256` cap) asking for day `change` before `posted` arrived (`x = posted - 1`). CareMemory V1's direct `believed_at()` API passes (`1/1` here; `84/84` on the 24-month replay), yet `assemble()` omits `initial` and packs routine noise (`review routine-11 routine-5 routine-7`, `206` tokens — [`trials.csv#L10`](carememory/results/original_bench_parity/trials.csv#L10), [`results.json`](carememory/results/original_bench_parity/results.json)), whereas Care Ledger returns `initial review` (`132` tokens — [`trials.csv#L25`](careledger/evidence/vector/trials.csv#L25)). The original in-place revision update excluded earlier versions during packet assembly. The [V3 report](docs/V3_RESULTS.md) traces the subsequent repairs.

| Evaluation Slice (`n`) | Metric Scored | Budget / Condition (Realized Tokens) | Care Ledger | CareMemory V1 (`eRST`) | Contrast & Notes |
|---|---|---|---:|---:|---|
| **LongMemEval-S** (`PB-LME-02`, `470`) | All gold sessions contained | `2,048` cap (`2,026` vs `2,031` tok) | **388/470** (82.55%) | **448/470** (95.32%) | `+12.8 pp` (`+14.3 pp` at `512`; MiniLM `k=12`: `386/470`) |
| **Structured History** (`INT-SYN-01`, `64`) | Exact packet + `0` detached rule | `256` cap (`139.5` vs `233.2` tok) | **64/64** (100.0%) | **32/64** (50.0%) | `-50.0 pp` (`before`/`late` fail; `eRST_no_closure`: `3/64`, `45.3%` det) |
| **API vs Packet Split** (`INT-LH-01`, `84`) | 24-month as-of belief checks | `6m/12m/24m` (`149` vs `500` tok) | **84/84** (`assemble`) | **84/84** (`believed_at`), **12/84** (`assemble`) | Packet path breaks despite intact underlying belief API |
| **Health Analogues** (`HA-02`, `56`) | Complete required records | `512` cap (`149` vs `500` tok `LongMed`) | **48/56** (`LongMed` inst+obs: `0/8`) | **48/56** (`LongMed` inst+obs: `8/8`) | CareMemory adds cross-visit obs, loses `MedMemory` loc (`0/8` vs `8/8`) |
| **LoCoMo Cat 1–4** (`PB-LCM-02`, `1,533`) | All gold turns contained | `256` cap (`235.2` vs `241.1` tok) | **491/1,533** (32.03%) | **367/1,533** (23.94%) | `-8.1 pp` tight-budget loss; flips to `+3.0 pp` at `2,048` (`848` vs `802`) |
| **Unanswerable** (`LME _abs` + `LoCoMo Cat 5`, `476`) | Empty-packet abstention | `256`–`2,048` caps (`1.7`–`40.1` items ret.) | **0/30** + **0/446** | **0/30** + **0/446** | Neither abstains cleanly; end-to-end LLM refusal *not measured* |

The public runs measured evidence retrieval and empty packets. They did not generate or score final answers. Nominal caps hide unequal candidate pools (Care Ledger `bm25`/`vector` cap at `k = 12` vs `k = 40` RRF in CareMemory) and latency (`71` vs `1,050 ms/Q` on `LongMemEval-S @ 2048`; `290 ms/Q` on `MAB qa2` in CareMemory from eager full-history decryption). `HA-02` reflects synthetic analogues rather than clinical datasets. Full multi-budget tables, `RUN-CM-NATIVE-01` noise/extractor ablations (`100%` oracle vs `33.3%` regex on `10x` noise), and SHA-256 checksums live in [`docs/readme-appendix.md`](docs/readme-appendix.md).

---

## Where it stands, and what comes next

- **Now** — The preview supports deterministic visit preparation, reviewed synthetic measurements, read-only MCP tools and simulated recovery. The Android reader and companion screen compiled as Kotlin classes. The full Android app build and iOS compilation remain unverified.
- **Next** — Build deterministic summaries with coverage and missing-data checks, then personal baselines, versioned care plans, medication records and reminder reconciliation. The [execution log](docs/SPRINT_STATUS.md) tracks the order and [known failures](docs/KNOWN_FAILURES.md).
- **Still open** — Live device permissions, authenticated phone-to-PC sync, reliable free-form answers, external effects and clinical validation. The [V3 evaluation](docs/V3_RESULTS.md) matched the flat hybrid control on all 10,716 public retrieval trials. That comparison found no measurable discourse advantage under the tested ingestion method.

### Documentation

- Preview setup & component tests — [Debugging guide](docs/preview/COMPONENTS.md) · [Connector guide](connectors/README.md) · [Local test evidence](docs/preview/B16.txt)
- Research progress — [V3 results](docs/V3_RESULTS.md) · [V3.1 continuation](docs/V3_1_CONTINUATION_RESULTS.md) · [Benchmark registry](docs/BENCHMARK_REGISTRY.md)
- Architecture & state lifecycles: [`docs/architecture.md`](docs/architecture.md) · [`docs/state-machines.md`](docs/state-machines.md) · [`docs/workflow-review.md`](docs/workflow-review.md)
- Full appendix, run ledger & parity comparison: [`docs/readme-appendix.md`](docs/readme-appendix.md) · [`docs/evalruns.md`](docs/evalruns.md) · [`ARCHITECTURE_COMPARISON.md`](carememory/results/original_bench_parity/ARCHITECTURE_COMPARISON.md)
- Evaluation protocols & reproduction instructions: [`docs/evaluation.md`](docs/evaluation.md) · [`docs/external-benchmarks.md#reproduce`](docs/external-benchmarks.md#reproduce) · [`careledger/README.md`](careledger/README.md) · [`carememory/README.md`](carememory/README.md)
