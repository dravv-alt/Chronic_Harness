# Long Horizon Agentic Harness for Chronic Care

A local-only runtime for agents that need to carry care work across visits.

Imagine a synthetic patient whose scheduled transport instruction (`initial`) carries a mandatory safety check (`review`). Days later, an update arrives late: an amended instruction (`amended`) was actually supposed to take effect earlier (`change`), even though nobody recorded it until day `posted`. When a care agent reopens the case later, it must know what applies now, reconstruct what the team reasonably believed on the day before the update arrived, check whether the caller's role is permitted to view restricted notes, and carry follow-up work forward safely.

This project is building a fully local runtime—processing, storage, retrieval, models, and access rules running on local machines—so independent care agents can reconstruct patient history, verify governing rules, and eventually act through audited tools. Today, the repository implements and evaluates the governed memory layer (plus a simulated follow-up task queue). Permitted agent tool calling and an MCP integration layer come next.

---

## How the harness is meant to work

Tracing that same transport follow-up case shows where the runtime stands today versus what comes next:

```text
[1] Record what changed        [Implemented] -> ingest `amended` (effective `change`, recorded `posted`) + `review`
[2] Reconstruct history        [Evaluated*]  -> resolve what applied on day `t` given knowledge on day `x`
[3] Assemble permitted packet  [Evaluated*]  -> bind mandatory checks, hide restricted notes, stamp receipt
[4] Decide next step           [Simulated**] -> re-check grant, head version, blocking checks, & open conflicts
[5] Call a permitted tool      [Planned]     -> invoke an allowed workflow action through MCP
[6] Record the outcome         [Partial**]   -> log attributable action (**internal `outbox` row today)
```

Stages `[1]`–`[3]` run across two local memory backends (`*` see Section 4 for where CareMemory's packet path diverges). In stages `[4]` and `[6]`, Care Ledger runs a lease-based worker over a SQL `outbox`: when a scheduled follow-up comes due, it re-verifies grants, superseding revisions, blocking conditions, and unresolved conflicts, then writes one simulated internal `outbox` row plus a decision receipt—not arbitrary tool execution or external clinical calls.

Stage `[5]` adds general **tool calling** (executing workflow actions through permitted interfaces) connected over **MCP** as the planned agent-to-tool transport. MCP exposes tool interfaces locally, while the harness gateway keeps enforcing permissions, scopes, and audit trails. External clinical review and live integrations remain planned.

---

## What we built first: governed memory

Governed memory comes first because a tool can fire cleanly and still act on a superseded rule, an expired exception, or an unguarded instruction. We built and tested three local separations:

- **What applied on a date versus what the system knew on that date (bitemporal history).** Separating real-world effect (`valid_from`/`to`) from knowledge arrival (`tx_from`/`to`) keeps `amended` authoritative after `posted` while preserving `initial` when querying day `change` as of `posted - 1`.
- **Finding a note versus keeping its rules attached (dependency closure).** Isolated passage ranking drops `review`. Both implementations bind instructions with mandatory conditions and exceptions into one atomic bundle, withholding dependents rather than emitting unguarded orders.
- **What exists in storage versus what this role may see (governed access and erasure).** In the evaluated tests, Care Ledger withholds any instruction whose guard is hidden or over budget (`insufficient` status plus receipt), while CareMemory blocks sensitive-governor dependents or emits non-sensitive stubs for restricted or erased links without exposing hidden payloads.

We benchmark two local-only implementations inside this harness. **Care Ledger** ([`careledger/`](careledger/)) stores typed clinical events in local SQLite or PostgreSQL, joins parent/guard chains with BM25 ranking alongside a simulated `outbox` worker, and anchors our structured baseline. **CareMemory / eRST** ([`carememory/`](carememory/)) stores per-record `AES-256-GCM` encrypted payloads in SQLite with key shredding and hybrid FTS5 + local ONNX cosine search over an eRST dependency graph, testing whether hybrid retrieval lifts multi-visit recall without losing safety guarantees.

---

## The evidence

On public multi-session retrieval, CareMemory's hybrid ranker recovers substantially more required sessions than Care Ledger (`448/470` vs `388/470` at a nominal `2,048`-token cap), **but an in-place revision update cuts CareMemory's internal structured history pass rate in half (`32/64` vs `64/64`)**.

![Comparison of public LongMemEval-S session retrieval across token caps and internal INT-SYN-01 historical correctness with closure detachment rates.](docs/assets/fig_lead_evidence.png)
*Parity runs `RUN-CM-PARITY-01` vs `RUN-CL-*` (zero LLM answer-generation calls). Panel A scores all gold sessions contained on `LongMemEval-S` (`n = 470`); Panel B scores synthetic bitemporal packets and guard detachment on `INT-SYN-01 @ 256` (`n = 64`), showing why missing closure causes rule detachment (`39.1%–100.0%`) while in-place closing drops CareMemory to `32/64` (`0/32` pre-revision).*

That failure appears in a concrete trace (`seed = 100`, `transport`, `noise = 12`, `late`, `256` cap) asking for day `change` before `posted` arrived (`x = posted - 1`). CareMemory's direct `believed_at()` API passes (`1/1` here; `84/84` on the 24-month replay), yet `assemble()` omits `initial` and packs routine noise (`review routine-11 routine-5 routine-7`, `206` tokens — [`trials.csv#L10`](carememory/results/original_bench_parity/trials.csv#L10), [`results.json`](carememory/results/original_bench_parity/results.json)), whereas Care Ledger returns `initial review` (`132` tokens — [`trials.csv#L25`](careledger/evidence/vector/trials.csv#L25)). [`revision.py`](carememory/src/carememory/revision.py#L308-L311) mutates `valid_to` and `tx_to` in place, causing `closure.py` to exclude earlier versions inside `assemble()`.

| Evaluation Slice (`n`) | Metric Scored | Budget / Condition (Realized Tokens) | Care Ledger | CareMemory (`eRST`) | Contrast & Notes |
|---|---|---|---:|---:|---|
| **LongMemEval-S** (`PB-LME-02`, `470`) | All gold sessions contained | `2,048` cap (`2,026` vs `2,031` tok) | **388/470** (82.55%) | **448/470** (95.32%) | `+12.8 pp` (`+14.3 pp` at `512`; MiniLM `k=12`: `386/470`) |
| **Structured History** (`INT-SYN-01`, `64`) | Exact packet + `0` detached rule | `256` cap (`139.5` vs `233.2` tok) | **64/64** (100.0%) | **32/64** (50.0%) | `-50.0 pp` (`before`/`late` fail; `eRST_no_closure`: `3/64`, `45.3%` det) |
| **API vs Packet Split** (`INT-LH-01`, `84`) | 24-month as-of belief checks | `6m/12m/24m` (`149` vs `500` tok) | **84/84** (`assemble`) | **84/84** (`believed_at`), **12/84** (`assemble`) | Packet path breaks despite intact underlying belief API |
| **Health Analogues** (`HA-02`, `56`) | Complete required records | `512` cap (`149` vs `500` tok `LongMed`) | **48/56** (`LongMed` inst+obs: `0/8`) | **48/56** (`LongMed` inst+obs: `8/8`) | CareMemory adds cross-visit obs, loses `MedMemory` loc (`0/8` vs `8/8`) |
| **LoCoMo Cat 1–4** (`PB-LCM-02`, `1,533`) | All gold turns contained | `256` cap (`235.2` vs `241.1` tok) | **491/1,533** (32.03%) | **367/1,533** (23.94%) | `-8.1 pp` tight-budget loss; flips to `+3.0 pp` at `2,048` (`848` vs `802`) |
| **Unanswerable** (`LME _abs` + `LoCoMo Cat 5`, `476`) | Empty-packet abstention | `256`–`2,048` caps (`1.7`–`40.1` items ret.) | **0/30** + **0/446** | **0/30** + **0/446** | Neither abstains cleanly; end-to-end LLM refusal *not measured* |

Public suites run without an LLM generator and score evidence retrieval (or empty-packet abstention), not final answer correctness. Nominal caps hide unequal candidate pools (Care Ledger `bm25`/`vector` cap at `k = 12` vs `k = 40` RRF in CareMemory) and latency (`71` vs `1,050 ms/Q` on `LongMemEval-S @ 2048`; `290 ms/Q` on `MAB qa2` in CareMemory from eager full-history decryption). `HA-02` reflects synthetic analogues rather than clinical datasets. Full multi-budget tables, `RUN-CM-NATIVE-01` noise/extractor ablations (`100%` oracle vs `33.3%` regex on `10x` noise), and SHA-256 checksums live in [`docs/readme-appendix.md`](docs/readme-appendix.md).

---

## Where it stands, and what comes next

- **Now:** Both local memory engines (`careledger/` and `carememory/`), Care Ledger's simulated `outbox` worker, and benchmark suites run locally. Open memory regressions include CareMemory's in-place bitemporal `assemble()` bug, token-length bundle ranking penalties (`8/11` vs `21/21` on `INT-STR-01`), `0/476` abstentions on unanswerable queries in both backends, and fragile heuristic extraction beyond oracle labels.
- **Next:** Fix historical slice reconstruction and calibrated abstention thresholds until CareMemory passes the synthetic history and deletion suites, then build permission-checked agent **tool calling** over an **MCP** integration layer so local agents can execute permitted actions across visits rather than recording simulated `outbox` rows.
- **Not yet demonstrated:** End-to-end multi-turn care-agent reliability over tools, fine-tuned local model clinical extraction, live external EHR or messaging integrations, regulatory compliance, or clinical validity.

### Documentation

- Architecture & state lifecycles: [`docs/architecture.md`](docs/architecture.md) · [`docs/state-machines.md`](docs/state-machines.md) · [`docs/workflow-review.md`](docs/workflow-review.md)
- Full appendix, run ledger & parity comparison: [`docs/readme-appendix.md`](docs/readme-appendix.md) · [`docs/evalruns.md`](docs/evalruns.md) · [`ARCHITECTURE_COMPARISON.md`](carememory/results/original_bench_parity/ARCHITECTURE_COMPARISON.md)
- Evaluation protocols & reproduction instructions: [`docs/evaluation.md`](docs/evaluation.md) · [`docs/external-benchmarks.md#reproduce`](docs/external-benchmarks.md#reproduce) · [`careledger/README.md`](careledger/README.md) · [`carememory/README.md`](carememory/README.md)
