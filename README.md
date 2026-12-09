# Chronic Harness

**Governed bitemporal dependency bundles for bounded-context longitudinal memory.**

Longitudinal agents take in timestamped care streams — instructions, retroactive revisions, blocking clinical checks, temporary exceptions, observations, caregiver claims, consent policies, and role-scoped context budgets — and output an atomic, policy-checked evidence packet plus a verifiable audit receipt (with zero generative LLM calls inside the benchmarked retrieval substrate). Ranking isolated chunks detaches governing safety rules up to 78.1% of the time under tight budgets (`256` tokens), while feeding full history breaks bounded context windows (`1,187` to `3,820` tokens). This repository compares two local SQLite/PostgreSQL architectures side by side: **Care Ledger** ([`harness/`](harness/)), a complete bitemporal ledger with a durable task worker, and **`carememory v1`** ([`carememory/`](carememory/)), an experimental encrypted `eRST-GraphRAG` engine whose hybrid retrieval gains up to `+14.3 pp` on long-horizon public memory (`LongMemEval-S @ 512`) while exposing a reproducible in-place revision bug in historical `assemble()` calls.

---

## The problem

Picture a synthetic patient whose active transport order (`amended`) was backdated to take effect on day `change`, posted late on day `posted`, and gated by a mandatory safety check (`review`) amidst `12` to `48` routine visit notes. Now ask a downstream agent at `256` tokens what care rule applied at `t = change, x = posted - 1` (after the change date, before the amendment was recorded) versus today (`t = 89, x = 89`).

Independent chunk rankers treat instructions and their safety clauses as separable passages. On `INT-SYN-01 @ 256` (`n = 64`), **BM25 (`k = 12`) detaches governing conditions on `39.1%` of queries (`25/64`) and MiniLM vector search (`k = 12`) detaches them on `78.1%` (`50/64`), collapsing full-packet correctness to `6.2%` (`4/64`)**. Stripping dependency closure from Care Ledger drops correctness straight to `0.0%` (`0/64`) with `100.0%` detachment. A downstream planner receives `"proceed with transport"` without the `"unless review holds"` condition that makes the action safe.

---

## What we built

Instead of letting a vector or lexical score emit fragments, Chronic Harness splits memory assembly across two explicit invariants:

1. **Hard-edge bundle closure before token packing.** Retrieved roots pull all mandatory dependencies (`CONDITION_ON`, `EXCEPTION_TO`, `AUTHORIZED_BY`, active `SUPERSEDES` head) into one indivisible bundle. If any mandatory node or edge is unauthorized, deleted, or exceeds the remaining token budget, the entire dependent instruction is withheld (or surfaced as a non-leaking stub) rather than emitted unguarded. Care Ledger stores these links in relational revision chains ranked by BM25; **`carememory v1`** extends this to an **Enhanced Rhetorical Structure Theory (eRST) dependency graph** scored by SQLite FTS5 + ONNX CUDA `all-MiniLM-L6-v2` Reciprocal Rank Fusion (RRF), backed by per-unit `AES-256-GCM` encryption and a SHA-256 `GENESIS` audit chain.
2. **Two-time (`valid_from`, `tx_from`) visibility separated from access & deletion.** Every query specifies both real-world validity (`t`) and system knowledge (`x`) alongside the caller's authenticated role and present-day retention state, so past beliefs cannot be rewritten by late updates while deleted secrets stay redacted even in historical snapshots.

```mermaid
flowchart TD
    Q["Query (text, role, t valid_at, x known_at, token_budget)"] --> R["Heuristic Retrieval: FTS5 + ONNX Cosine RRF or BM25"]
    R --> T["Bitemporal Filter: valid_at(t, x) on records & edges"]
    T --> P["Policy & Erasure Gate: role consent + key-shredded tombstones"]
    P --> C["Hard-Edge Closure: bind guard / exception / superseding head"]
    C -->|"Fits complete bundle & authorized"| B["Atomic Budget Packer -> Rendered Packet + Audit Receipt"]
    C -->|"Missing guard / denied / over budget"| W["Withhold Whole Bundle or Emit Restricted Stub"]
```

*Where retrieval ends and governance begins:* scoring proposes candidate roots (`R`), but bitemporal visibility (`T`), consent/erasure (`P`), and hard-edge closure (`C`) decide atomically whether any instruction can enter the output packet (`B`). Tracing one synthetic event through `carememory v1` illustrates the path: storing an `amended` instruction + `CONDITION_ON` `review` edge encrypts payloads into SQLite (`AES-256-GCM`), indexes unencrypted terms via FTS5 (cleared on key shred) and MiniLM vectors, fuses lexical+dense candidates on read, checks `valid_at(t, x)` and consent scope, closes mandatory edges into a `[BUNDLE ...]` block, fits whole bundles under the regex/token cap, and appends a hash-chained receipt (`0` LLM generation calls).

---

## The result

Across internal synthetic and authored clinical probes, dependency closure eliminates instruction detachment (`0.0%` vs `45.3%–100.0%` without closure), and `carememory v1` unlocks cross-visit instruction-plus-observation retrieval on `LongMedBench @ 512` (`8/8` vs `0/8`), **but an in-place revision update cuts `carememory v1` synthetic bitemporal assembly from `100.0%` to `50.0%`**.

![Figure 1: Dependency closure eliminates safety-rule detachment across Care Ledger and carememory v1 on INT-SYN-01 @ 256, and carememory v1 gains cross-visit instruction+observation retrieval on LongMedBench @ 512, while its in-place revision bug drops pre-revision synthetic and MedMemory temporal localization accuracy to 0%.](docs/assets/fig1_governance_and_health_analogues.png)
*Figure 1 — Panel A & B (`INT-SYN-01 @ 256` budget, `n = 64`): both Care Ledger and `carememory v1` achieve `0.0%` rule detachment vs `39.1%` (BM25), `78.1%` (MiniLM), `45.3%` (`eRST_no_closure`), and `100.0%` (`CL No-Closure`), while Care Ledger uses `139.5` actual tokens vs `1,187.2` full history (`-88.3%`). Caveat: Care Ledger `governed` and `Temporal SQL` control share clean typed edges, and `carememory v1` stalls at `50.0%` because `assemble()` drops `before`/`late` revisions (`0/16` each). Panel C (`HA-02 @ 512`, `n = 8` per task): `carememory v1` resolves `8/8` cross-visit instruction+observation queries where Care Ledger's `heads` filter blocks `observation` candidates (`0/8`), but `carememory` scores `0/8` on `MedMemory` temporal localization for the same bitemporal reason. Plotting script: [`plot_readme_figures.py`](docs/assets/plot_readme_figures.py).*

On general public-memory benchmarks with flat timestamps (`effective = 0, recorded = 0`), `carememory v1`'s hybrid FTS5 + ONNX MiniLM retrieval outperforms Care Ledger across LongMemEval-S and MemoryAgentBench `qa2`, yet loses on tight-budget LoCoMo (`-8.1 pp @ 256`) and neither system abstains on unanswerable queries (`0/476`).

![Figure 2: Public benchmark budget sweep from 256 to 2048 tokens comparing carememory v1 against Care Ledger governed, BM25 (k=12), and MiniLM vector (k=12) across LongMemEval-S, LoCoMo Cat 1-4, and MemoryAgentBench ruler_qa2_421K.](docs/assets/fig2_public_budget_sweep.png)
*Figure 2 — Budget sweep across `256 / 512 / 1,024 / 2,048` configured tokens (zero LLM answer generation; retrieval containment only). `carememory v1` leads LongMemEval-S (`n = 470`) by `+14.3 pp` at `512` (`81.70%` vs `67.45%`) and `+12.8 pp` at `2048` (`95.32%`), and leads MemoryAgentBench `qa2` (`n = 100`, `3,307` docs) by `+8.0 pp` at `2048` (`81.0%` vs `73.0%`). Adjacent failures: on LoCoMo (`n = 1,533`), `carememory v1` trails Care Ledger by `-8.1 pp` at `256` (`23.94%` vs `32.03%`) until `2,048` (`+3.0 pp`), while `BM25`/`Vector` flatten after `1,024` due to their fixed `k = 12` ceiling (`12.0` vs `26.4–39.8` packed turns). All four methods emit `0/30` (`LongMemEval _abs`) and `0/446` (`LoCoMo Cat 5`) empty packets. Caveat: GPU embeddings differ in sequence cap (`256` Care Ledger vs `128` `carememory v1`). Plotting script: [`plot_readme_figures.py`](docs/assets/plot_readme_figures.py).*

### Headline Comparative Results (Selected Operating Budgets)

| Benchmark / Split (`n`) | Metric Unit | Care Ledger (`governed`) | `carememory v1` (`eRST`) | Reference Baseline / Ablation | Delta (`cm - gov`) & Key Caveat |
|---|---|---:|---:|---:|---|
| **`INT-SYN-01`** `@256` (`n=64`) | Full-packet pass (`0` detached) | **100.0%** (`139.5` tok) | 50.0% (`233.2` tok) | SQL ctrl **100.0%** · No-Clos `4.7%` (`45.3%` det) | **-50.0 pp** (`before`/`late = 0%` in `assemble()`, `100%` in `believed_at()`) |
| **`INT-GOV-01`** (`n=160`) | Exact policy/deletion match | **160 / 160** (100.0%) | 152 / 160 (95.0%) | Access **96/96** · Conflict **24/24** | `-8` deletion stubs at `(t=1, x=1)` from in-place close |
| **`INT-LH-01`** `24m` (`n=48`) | Bitemporal checks | **48 / 48** (`149` tok) | `assemble`: 4/48 · `believed_at`: **48/48** (`500` tok) | Full hist `3,820` tok · Worker **30/30** (`N/A` cm) | Direct belief intact (`48/48`); unified assembly breaks (`-44/48`) |
| **`INT-STR-01`** `180d` | Longitudinal streaming replay | **21 / 21** (100.0%) | 8 / 11 (72.7% parity scope) | — | `-b.score / tokens` ranking evicts governed order under 32 noise |
| **`HA-02`** `@512` (`n=56`) | Required evidence complete | 48 / 56 (`MedMem` **16/16**, `LongMed` joint 0/8) | 48 / 56 (`LongMed` **16/16**, `MedMem` loc 0/8) | Vector `k=12`: 28/56 · `No-Clos`: 24/56 | Inverse trade: `cm` wins `Inst+Obs` (`+8/8`), loses `Temporal Loc` (`-8/8`) |
| **`S1–S7` Sealed** `100x` (`budget=700`, `n=5` seeds) | Bundle / Decision (`oracle` vs `rules`) | Not run (`native` schema) | Oracle **1.00 / 1.00** (`675.2` tok) | `No-Clos` `0.67 / 0.80` · `B2` `0.13 / 0.07` | Phase-2 `rules`/`slm` @10x drops to **0.33 / 0.33** & `50.0%` leak |
| **`PB-LME-02`** `@512` (`n=470`) | All gold sessions contained | 67.45% (`492.2` tok, `536` ms) | **81.70%** (`496.1` tok, `69` ms) | `pref`: `cm` **96.7%** vs `gov` `50.0%` · `k=12` vec `63.4%` | **+14.3 pp** (`7.7×` faster; `@2048` `95.32%` vs `82.55%`, `+12.8 pp`) |
| **`PB-LCM-02`** `@256` (`n=1,533`) | All gold turns contained | **32.03%** (`235.2` tok, `88` ms) | 23.94% (`241.1` tok, `41` ms) | `@2048`: `cm` **55.32%** vs `gov` `52.32%` (`bm25` `45.14%`) | **-8.1 pp @256**, reversing to **+3.0 pp @2048** |
| **`PB-MAB-03` `qa2`** `@2048` (`n=100`) | Reference answer string match | 73.0% (`2026.7` tok, `1,187` ms) | **81.0%** (`2022.2` tok, `290` ms) | `88` entity items: **90.91%** `cm` vs `79.55%` `gov` | **+8.0 pp**; `12` binary `yes/no` score `1/12` (`cm`) / `3/12` (`gov`) |
| **Unanswerable** `_abs` (`30`) + `Cat 5` (`446`) | Empty-packet abstention | **0 / 30** + **0 / 446** | **0 / 30** + **0 / 446** | End-to-end LLM refusal: *not measured* | Both fail abstention (`1.7–40.1` returned distractor chunks) |

Full multi-budget grids (`256..2048`), LongMemEval/LoCoMo per-category scores, MAB binary-vs-entity splits, `S1` compression curves (`6,968` full history → `653` tokens at `budget = 700`), and SHA-256 dataset digests are in **[the evaluation appendix](docs/readme-appendix.md)**.

---

## How we evaluated it

- **Four distinct tiers, never averaged together**: Internal longitudinal/governance probes (`INT-*`), native `S1–S7` sealed noise & extractor sweeps (`200..204`, `budget = 700`), authored healthcare analogues (`HA-02`), and three public-memory corpora (`PB-*`) score different units (bundle validity, scenario verdicts, sessions, turns, and string presence) and remain separated throughout.
- **Controlled vs asymmetric experimental variables**: Internal suites share identical scenarios, seeds (`100..107`), regex token counters, and role scopes. Public adapters share exact chunking (`3,500`-char non-overlapping splits, `effective = 0, recorded = 0`), query truncation (`question[:200]`), and RTX 3050 ONNX `all-MiniLM-L6-v2` weights (`batch_size = 64`), *but* Care Ledger `bm25`/`vector` cap candidates at `top_k = 12` (starving `LoCoMo @ 2,048` at `12.0` chunks) and encode `max_length = 256`, whereas `carememory v1` fuses `k = 40` FTS5 + cosine candidates at `max_length = 128`. Native `B1`/`B3` tie `eRST` (`1.00`) on `S1–S7` because `budget = 700` is loose enough to pull both parts independently into vector results at `38–218` CSUs.
- **What these scorers measure and what they miss**: All runs execute with `generative_model_calls = 0`. Passing `PB-LME-02` proves the packet contains every gold session ID (not that a specific span inside a multi-turn session succeeded); passing `PB-MAB-03` tests literal word-boundary string occurrence (penalizing `12` binary yes/no items to `0–25%`); and non-empty packets on `_abs`/`Cat 5` expose uncalibrated fallback retrieval rather than measuring whether a downstream LLM refuses anyway. End-to-end free-text QA accuracy is **not measured**.

---

## What broke / What we learned

1. **In-place revision updates break historical `assemble()`, even when `believed_at()` is 100% right.**  
   On the exact same query (`seed = 100, transport, noise = 12, question = late, budget = 256`), an agent asks what applied at `t = change` before the late amendment arrived (`x = posted - 1`):
   - **Input → Expected**: `(t=change, x=posted-1)` → `initial review` (`Care Ledger` returns `initial review` in `132` tokens, `correct = 1` — [`evidence/vector/trials.csv#L25`](evidence/vector/trials.csv#L25)).
   - **Actual (`carememory v1`)**: `assemble()` returns `review routine-11 routine-5 routine-7` (`206` tokens, `correct = 0` — [`carememory/results/original_bench_parity/trials.csv#L10`](carememory/results/original_bench_parity/trials.csv#L10)), omitting `initial` entirely despite direct `true_at()`/`believed_at()` returning `1.0` (`84/84` on `INT-LH-01`, `1.0/1.0` on `INT-SYN-01`).
   - **Verified root cause**: [`revision.py#L308-L311`](carememory/src/carememory/revision.py#L308-L311) overwrites superseded rows in place (`UPDATE csu SET valid_to=?, tx_to=?`) while [`closure.py#L23-L33`](carememory/src/carememory/closure.py#L23-L33) rejects whenever `t >= valid_to` OR `x >= tx_to`, hiding pre-revision beliefs across `INT-SYN-01` (`0.50`), `INT-GOV-01` tombstones (`24/32`), `INT-LH-01` (`12/84`), `INT-STR-01` Day 120, and `HA-02` temporal localization (`0/8`).

2. **Without hard-edge closure, both engines detach mandatory safety rules — and per-token normalization penalizes complete bundles.**  
   Turning off closure (`eRST_no_closure`) on `seed = 100, current, budget = 256` flips the output from `amended quotation review` (`212` tok, `correct = 1`) to `amended quotation routine-2 routine-6` (`245` tok, `detached = 1, correct = 0` — [`trials.csv#L26-L27`](carememory/results/original_bench_parity/trials.csv#L26-L27)). Across `INT-SYN-01 @ 256`, correctness drops **`50.0% → 4.7%` (`-45.3 pp`)**; on native `S1–S7 @ 100x` noise, bundle recall drops **`100.0% → 66.7%` (`-33.3 pp`)** and decision accuracy drops **`100.0% → 80.0%` (`-20.0 pp`)**. Separately, dividing bundle score by token size (`-b.score / max(1, b.tokens)`, [`assemble.py#L309`](carememory/src/carememory/assemble.py#L309)) lets short distractors evict complete clinical bundles on `INT-STR-01` (`8/11`).

3. **Three non-obvious operational bottlenecks limit `v1` in production.**  
   First, `_compute_full_history_tokens()` decrypts and tokenizes the entire history on every `assemble()` call ([`assemble.py#L160-L182`](carememory/src/carememory/assemble.py#L160-L182)), holding `PB-MAB-03` (`3,307` docs) at **`289–308 ms/Q`** even for a `256`-token answer. Second, verbose bundle headers (~`20` metadata tokens per bundle) plus uncalibrated `LIMIT 40` fallbacks cause the `LoCoMo @ 256` penalty (`-8.1 pp`) and `0/476` unanswerable abstentions across *both* codebases. Third, swapping structured ingestion for regex extraction (`ingest/rules.py`, which offline `ingest/slm.py` currently mirrors) drops native `S1–S7` bundle recall from **`100.0%` to `33.3%`** and spikes `mental_health` access leakage **`0.0% → 50.0%`** because phrasing mismatches bypass pattern rules.

---

## Project status and references

| Status | Care Ledger ([`harness/`](harness/)) | `carememory v1` ([`carememory/`](carememory/)) |
|---|---|---|
| **Works today (measured)** | Bitemporal SQLite/PostgreSQL lineage (`100%` `INT-SYN-01`), `160/160` `INT-GOV-01`, `48/48` `INT-LH-01`, `21/21` `INT-STR-01`, durable outbox worker (`30/30`) | `AES-256-GCM` encryption + key shredding (`0` residual index hits), SHA-256 audit hash chain, hybrid FTS5+CUDA retrieval (`81.7%` LME `@512`), `LongMedBench` `16/16` (`@512`) |
| **Experimental / defects** | `heads` excludes `observation` for `reviewer` (`0/8` `LongMedBench` joint); `0/476` empty-packet abstention; worker lease edge cases ([state-machines](docs/state-machines.md)) | In-place revision overwrite (`50%` `INT-SYN-01`, `12/84` `INT-LH-01`, `24/32` del); `-b.score/tokens` size penalty (`8/11` `INT-STR-01`); `~290–308 ms` `MAB qa2` decryption overhead; `33.3%` regex extractor; `0/476` abstention |
| **Not validated / planned** | End-to-end free-text clinical QA accuracy; natural-language split-assertion admission; real external SMS/EHR delivery side effects | Fine-tuned local SLM weight extraction (`ingest/slm.py`); multi-patient scale `> 3,307` chunks; external clinical datasets beyond team-authored `HA-02` |

### References & Supporting Documentation

- **Full Metrics & Dataset Provenance**: [`docs/readme-appendix.md`](docs/readme-appendix.md) · [`docs/evalruns.md`](docs/evalruns.md) · [`ARCHITECTURE_COMPARISON.md`](carememory/results/original_bench_parity/ARCHITECTURE_COMPARISON.md)
- **Architecture & Protocols**: [`docs/architecture.md`](docs/architecture.md) · [`docs/state-machines.md`](docs/state-machines.md) · [`docs/evaluation.md`](docs/evaluation.md) · [`docs/external-benchmarks.md`](docs/external-benchmarks.md) · [`docs/workflow-review.md`](docs/workflow-review.md)
- **Care Ledger Evidence Logs & Diagnostics**: [`results.md`](results.md) · [`findings.md`](findings.md) · [`evidence/public-memory/analysis/diagnostics.json`](evidence/public-memory/analysis/diagnostics.json) · [`carememory/results/eval_report.md`](carememory/results/eval_report.md)
- **Chart Reproduction Script**: [`docs/assets/plot_readme_figures.py`](docs/assets/plot_readme_figures.py)
