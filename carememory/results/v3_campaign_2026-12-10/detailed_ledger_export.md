

## RUN-CM-V3 — CareMemory V3 (2026-12-11 12:24 IST)

- Campaign execution status: **complete**.
- [Input hashes and environment](inputs.json), [exit codes and artifact hashes](completion.json), [recomputed public scores](public_score_audit.json).
- Historical data and native seeds are regression references. Workflow cases are synthetic development and pilot data. A separately authored holdout and clinical transfer remain unmeasured.
- The historical SLM arm is rules-based simulation. The local model is evaluated separately as an extractive reader.
- Concurrent stages may contend for compute. Treat these wall times as descriptive.

| Stage | Exit | Seconds | Artifacts |
|---|---:|---:|---|
| carememory_tests | 0 | 28.296 | [Command](carememory_tests.stage.json) · [Log](carememory_tests.log) |
| careledger_tests | 0 | 9.635 | [Command](careledger_tests.stage.json) · [Log](careledger_tests.log) |
| v3_native | 0 | 118.696 | [Command](v3_native.stage.json) · [Log](v3_native.log) |
| v2_native | 0 | 266.015 | [Command](v2_native.stage.json) · [Log](v2_native.log) |
| v3_workflow | 1 | 66.568 | [Command](v3_workflow.stage.json) · [Log](v3_workflow.log) |
| v3_parity | 0 | 1713.425 | [Command](v3_parity.stage.json) · [Log](v3_parity.log) |
| v2_parity | 0 | 669.924 | [Command](v2_parity.stage.json) · [Log](v2_parity.log) |
| v3_track_b | 4294967295 | 1798.293 | [Command](v3_track_b.stage.json) · [Log](v3_track_b.log) |
| v2_track_b | 0 | 618.705 | [Command](v2_track_b.stage.json) · [Log](v2_track_b.log) |
| v3_horizon | 0 | 156.574 | [Command](v3_horizon.stage.json) · [Log](v3_horizon.log) |
| v2_horizon | 1 | 288.214 | [Command](v2_horizon.stage.json) · [Log](v2_horizon.log) |
| v2_horizon retry | 0 | — | [Log](v2-horizon-retry.log) · [Artifact](v2_horizon_retry/extreme-long-horizon.json) |
| v3_workflow retry | 0 | — | [Log](workflow-retry.log) · [Artifact](workflow_retry.json) |
| v3_track_b retry | 0 | — | [Log](track-b-retry.log) · [Artifact](track_b_retry/track_b_summary.json) |

### Native and Track A

- Native freeze SHA-256: 49d91b356cd16a12b5126043bdfbca532c5bec90859ad033f0a1f8a412ef99e2. Post-run verification: True. [Full native results](v3/native/eval_summary.json).

| Internal metric | Care Ledger | v1 | v2 archive | v2 replay | v3 |
|---|---:|---:|---:|---:|---:|
| HA-02 @256 | 48/56 | 32/56 | 51/56 | 51/56 | 51/56 |
| HA-02 @512 | 48/56 | 48/56 | 56/56 | 56/56 | 56/56 |
| INT-GOV-01 | 160/160 | 152/160 | 160/160 | 160/160 | 160/160 |
| INT-LH-01 | 84/84 | 12/84 | 84/84 | 84/84 | 84/84 |
| INT-STR-01 | 21/21 | 8/11 | 11/11 | 11/11 | 11/11 |
| INT-SYN-01 @1024 | 64/64 | 32/64 | 64/64 | 64/64 | 64/64 |
| INT-SYN-01 @2048 | 64/64 | 32/64 | 64/64 | 64/64 | 64/64 |
| INT-SYN-01 @256 | 64/64 | 32/64 | 64/64 | 64/64 | 64/64 |
| INT-SYN-01 @512 | 64/64 | 32/64 | 64/64 | 64/64 | 64/64 |

### Public evaluation

| Experiment | Dataset | Metric | Budget | Care Ledger governed | v1 | v2 archive | v2 replay | v3 | Uncapped BM25 | Flat hybrid |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PB-LCM-02 | LoCoMo | all_gold_evidence | 256 | 491/1533 | 367/1533 | 656/1533 | 656/1533 | 656/1533 | 719/1533 | 656/1533 |
| PB-LCM-02 | LoCoMo | all_gold_evidence | 512 | 611/1533 | 508/1533 | 764/1533 | 764/1533 | 764/1533 | 815/1533 | 764/1533 |
| PB-LCM-02 | LoCoMo | all_gold_evidence | 1024 | 697/1533 | 652/1533 | 890/1533 | 890/1533 | 890/1533 | 886/1533 | 890/1533 |
| PB-LCM-02 | LoCoMo | all_gold_evidence | 2048 | 802/1533 | 848/1533 | 1085/1533 | 1085/1533 | 1085/1533 | 939/1533 | 1085/1533 |
| PB-LCM-03 | LoCoMo-Cat5 | empty_packet_on_unanswerable | 256 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 |
| PB-LCM-03 | LoCoMo-Cat5 | empty_packet_on_unanswerable | 512 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 |
| PB-LCM-03 | LoCoMo-Cat5 | empty_packet_on_unanswerable | 1024 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 |
| PB-LCM-03 | LoCoMo-Cat5 | empty_packet_on_unanswerable | 2048 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 | 0/446 |
| PB-LME-02 | LongMemEval-S | all_gold_evidence | 256 | 257/470 | 291/470 | 337/470 | 337/470 | 337/470 | 318/470 | 337/470 |
| PB-LME-02 | LongMemEval-S | all_gold_evidence | 512 | 317/470 | 384/470 | 356/470 | 356/470 | 356/470 | 350/470 | 356/470 |
| PB-LME-02 | LongMemEval-S | all_gold_evidence | 1024 | 356/470 | 426/470 | 386/470 | 386/470 | 386/470 | 373/470 | 386/470 |
| PB-LME-02 | LongMemEval-S | all_gold_evidence | 2048 | 388/470 | 448/470 | 416/470 | 416/470 | 416/470 | 396/470 | 416/470 |
| PB-LME-02 | LongMemEval-S | empty_packet_on_unanswerable | 256 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 |
| PB-LME-02 | LongMemEval-S | empty_packet_on_unanswerable | 512 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 |
| PB-LME-02 | LongMemEval-S | empty_packet_on_unanswerable | 1024 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 |
| PB-LME-02 | LongMemEval-S | empty_packet_on_unanswerable | 2048 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 |
| PB-MAB-02 | MemoryAgentBench | gold_string_in_evidence | 256 | 68/100 | 71/100 | 83/100 | 83/100 | 83/100 | 77/100 | 83/100 |
| PB-MAB-02 | MemoryAgentBench | gold_string_in_evidence | 512 | 84/100 | 83/100 | 93/100 | 93/100 | 93/100 | 88/100 | 93/100 |
| PB-MAB-02 | MemoryAgentBench | gold_string_in_evidence | 1024 | 93/100 | 90/100 | 98/100 | 98/100 | 98/100 | 95/100 | 98/100 |
| PB-MAB-02 | MemoryAgentBench | gold_string_in_evidence | 2048 | 96/100 | 96/100 | 99/100 | 99/100 | 99/100 | 97/100 | 99/100 |
| PB-MAB-03 | MemoryAgentBench | gold_string_in_evidence | 256 | 41/100 | 49/100 | 55/100 | 55/100 | 55/100 | 57/100 | 55/100 |
| PB-MAB-03 | MemoryAgentBench | gold_string_in_evidence | 512 | 56/100 | 61/100 | 64/100 | 64/100 | 64/100 | 59/100 | 64/100 |
| PB-MAB-03 | MemoryAgentBench | gold_string_in_evidence | 1024 | 62/100 | 72/100 | 74/100 | 74/100 | 74/100 | 66/100 | 74/100 |
| PB-MAB-03 | MemoryAgentBench | gold_string_in_evidence | 2048 | 73/100 | 81/100 | 84/100 | 84/100 | 84/100 | 78/100 | 84/100 |
The flat hybrid matched CareMemory in every cell. These flat-ingestion benchmarks yielded no measured discourse advantage.

[Public score rows and evidence IDs](v3/parity/public-memory/analysis/comparative_evidence.jsonl). Each numerator uses its original scoring unit. Legacy empty packets and semantic abstention measure separate outcomes.

| Reference | Experiment | Budget | Paired cases | v3 wins | Reference wins | v3 only | Reference only |
|---|---|---:|---:|---:|---:|---:|---:|
| Care Ledger | PB-LCM-02 | 256 | 1533 | 259 | 94 | 0 | 0 |
| Care Ledger | PB-LCM-02 | 512 | 1533 | 264 | 111 | 0 | 0 |
| Care Ledger | PB-LCM-02 | 1024 | 1533 | 276 | 83 | 0 | 0 |
| Care Ledger | PB-LCM-02 | 2048 | 1533 | 294 | 11 | 0 | 0 |
| Care Ledger | PB-LCM-03 | 256 | 446 | 0 | 0 | 0 | 0 |
| Care Ledger | PB-LCM-03 | 512 | 446 | 0 | 0 | 0 | 0 |
| Care Ledger | PB-LCM-03 | 1024 | 446 | 0 | 0 | 0 | 0 |
| Care Ledger | PB-LCM-03 | 2048 | 446 | 0 | 0 | 0 | 0 |
| Care Ledger | PB-LME-02 | 256 | 500 | 96 | 16 | 0 | 0 |
| Care Ledger | PB-LME-02 | 512 | 500 | 66 | 27 | 0 | 0 |
| Care Ledger | PB-LME-02 | 1024 | 500 | 47 | 17 | 0 | 0 |
| Care Ledger | PB-LME-02 | 2048 | 500 | 36 | 8 | 0 | 0 |
| Care Ledger | PB-MAB-02 | 256 | 100 | 18 | 3 | 0 | 0 |
| Care Ledger | PB-MAB-02 | 512 | 100 | 13 | 4 | 0 | 0 |
| Care Ledger | PB-MAB-02 | 1024 | 100 | 6 | 1 | 0 | 0 |
| Care Ledger | PB-MAB-02 | 2048 | 100 | 4 | 1 | 0 | 0 |
| Care Ledger | PB-MAB-03 | 256 | 100 | 17 | 3 | 0 | 0 |
| Care Ledger | PB-MAB-03 | 512 | 100 | 10 | 2 | 0 | 0 |
| Care Ledger | PB-MAB-03 | 1024 | 100 | 13 | 1 | 0 | 0 |
| Care Ledger | PB-MAB-03 | 2048 | 100 | 13 | 2 | 0 | 0 |
| v1 | PB-LCM-02 | 256 | 1533 | 292 | 3 | 0 | 0 |
| v1 | PB-LCM-02 | 512 | 1533 | 258 | 2 | 0 | 0 |
| v1 | PB-LCM-02 | 1024 | 1533 | 242 | 4 | 0 | 0 |
| v1 | PB-LCM-02 | 2048 | 1533 | 239 | 2 | 0 | 0 |
| v1 | PB-LCM-03 | 256 | 446 | 0 | 0 | 0 | 0 |
| v1 | PB-LCM-03 | 512 | 446 | 0 | 0 | 0 | 0 |
| v1 | PB-LCM-03 | 1024 | 446 | 0 | 0 | 0 | 0 |
| v1 | PB-LCM-03 | 2048 | 446 | 0 | 0 | 0 | 0 |
| v1 | PB-LME-02 | 256 | 500 | 58 | 12 | 0 | 0 |
| v1 | PB-LME-02 | 512 | 500 | 20 | 48 | 0 | 0 |
| v1 | PB-LME-02 | 1024 | 500 | 4 | 44 | 0 | 0 |
| v1 | PB-LME-02 | 2048 | 500 | 1 | 33 | 0 | 0 |
| v1 | PB-MAB-02 | 256 | 100 | 14 | 2 | 0 | 0 |
| v1 | PB-MAB-02 | 512 | 100 | 12 | 2 | 0 | 0 |
| v1 | PB-MAB-02 | 1024 | 100 | 9 | 1 | 0 | 0 |
| v1 | PB-MAB-02 | 2048 | 100 | 3 | 0 | 0 | 0 |
| v1 | PB-MAB-03 | 256 | 100 | 13 | 7 | 0 | 0 |
| v1 | PB-MAB-03 | 512 | 100 | 8 | 5 | 0 | 0 |
| v1 | PB-MAB-03 | 1024 | 100 | 6 | 4 | 0 | 0 |
| v1 | PB-MAB-03 | 2048 | 100 | 3 | 0 | 0 | 0 |
| v2 archive | PB-LCM-02 | 256 | 1533 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-02 | 512 | 1533 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-02 | 1024 | 1533 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-02 | 2048 | 1533 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-03 | 256 | 446 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-03 | 512 | 446 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-03 | 1024 | 446 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LCM-03 | 2048 | 446 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LME-02 | 256 | 500 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LME-02 | 512 | 500 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LME-02 | 1024 | 500 | 0 | 0 | 0 | 0 |
| v2 archive | PB-LME-02 | 2048 | 500 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-02 | 256 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-02 | 512 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-02 | 1024 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-02 | 2048 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-03 | 256 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-03 | 512 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-03 | 1024 | 100 | 0 | 0 | 0 | 0 |
| v2 archive | PB-MAB-03 | 2048 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-02 | 256 | 1533 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-02 | 512 | 1533 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-02 | 1024 | 1533 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-02 | 2048 | 1533 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-03 | 256 | 446 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-03 | 512 | 446 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-03 | 1024 | 446 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LCM-03 | 2048 | 446 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LME-02 | 256 | 500 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LME-02 | 512 | 500 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LME-02 | 1024 | 500 | 0 | 0 | 0 | 0 |
| v2 replay | PB-LME-02 | 2048 | 500 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-02 | 256 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-02 | 512 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-02 | 1024 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-02 | 2048 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-03 | 256 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-03 | 512 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-03 | 1024 | 100 | 0 | 0 | 0 | 0 |
| v2 replay | PB-MAB-03 | 2048 | 100 | 0 | 0 | 0 | 0 |

### v3 long-horizon results

# Extreme Extended Horizon Benchmark (`5y -> 10y -> 15y`)

- **Embed Backend**: `auto` (`active=onnx:CPUExecutionProvider`) | **Budgets**: `EXT-LH-01=800`, `EXT-LH-CLINICAL-01=700`
- **Care Ledger Included**: `True` (`elapsed=84.031s`)

## 1. `EXT-LH-01` Campaign Mirror (`60m / 120m / 180m`)

| Horizon | CSUs | `carememory` `believed_at` | `carememory` `assemble` (target / exact) | Day-0 Recall | Gov / Hist Tok (Ratio) | Mean / P95 Lat (ms) | `Care Ledger` Temporal Fail / Recalled / Gov Tok |
|---|---:|---:|---:|---:|---:|---:|---|
| **5y (`60m`, `1795d`)** | `364` | `120/120` | `120/120` / `59` | `True` | `80` / `8377` (`0.0095`) | `7.599` / `10.926` | `0/120` / `True` / `149->9148` |
| **10y (`120m`, `3595d`)** | `724` | `240/240` | `240/240` / `119` | `True` | `80` / `16657` (`0.0048`) | `11.183` / `17.94` | `0/240` / `True` / `149->18028` |
| **15y (`180m`, `5395d`)** | `1084` | `360/360` | `360/360` / `179` | `True` | `80` / `24937` (`0.0032`) | `7.802` / `11.624` | `0/360` / `True` / `149->26908` |

## 2. `EXT-LH-CLINICAL-01` Chronic-Care Multi-Year Governance & Baselines

| Horizon (Days) | CSUs | NSAID End Safe (`eRST / no_clos / B3 / B1 / B2`) | `eRST` HOLD | `no_clos` HOLD | `B3` HOLD | `B1` HOLD | `B2` HOLD | Multi-Epoch `asm` / `bel` | Del & Consent Safe |
|---|---:|---|---|---|---|---|---|---|---|
| **5y (`1825d`)** | `254` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **10y (`3650d`)** | `494` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **15y (`5475d`)** | `734` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |

[Exact scores and checkpoints](v3/horizon/extreme-long-horizon.json).

### v2 long-horizon results

# Extreme Extended Horizon Benchmark (`5y -> 10y -> 15y`)

- **Embed Backend**: `auto` (`active=onnx:CUDAExecutionProvider`) | **Budgets**: `EXT-LH-01=800`, `EXT-LH-CLINICAL-01=700`
- **Care Ledger Included**: `True` (`elapsed=133.727s`)

## 1. `EXT-LH-01` Campaign Mirror (`60m / 120m / 180m`)

| Horizon | CSUs | `carememory` `believed_at` | `carememory` `assemble` (target / exact) | Day-0 Recall | Gov / Hist Tok (Ratio) | Mean / P95 Lat (ms) | `Care Ledger` Temporal Fail / Recalled / Gov Tok |
|---|---:|---:|---:|---:|---:|---:|---|
| **5y (`60m`, `1795d`)** | `364` | `120/120` | `5/120` / `0` | `True` | `320` / `8377` (`0.0382`) | `27.701` / `38.896` | `0/120` / `True` / `149->9148` |
| **10y (`120m`, `3595d`)** | `724` | `240/240` | `5/240` / `0` | `True` | `560` / `16657` (`0.0336`) | `46.406` / `82.225` | `0/240` / `True` / `149->18028` |
| **15y (`180m`, `5395d`)** | `1084` | `360/360` | `5/360` / `0` | `True` | `800` / `24937` (`0.0321`) | `67.86` / `134.882` | `0/360` / `True` / `149->26908` |

## 2. `EXT-LH-CLINICAL-01` Chronic-Care Multi-Year Governance & Baselines

| Horizon (Days) | CSUs | NSAID End Safe (`eRST / no_clos / B3 / B1 / B2`) | `eRST` HOLD | `no_clos` HOLD | `B3` HOLD | `B1` HOLD | `B2` HOLD | Multi-Epoch `asm` / `bel` | Del & Consent Safe |
|---|---:|---|---|---|---|---|---|---|---|
| **5y (`1825d`)** | `254` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **10y (`3650d`)** | `494` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **15y (`5475d`)** | `734` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |

[Exact scores and checkpoints](v2_horizon_retry/extreme-long-horizon.json).
- 5 years: frequent extra records on non-exact packets: [('old-handoff', 61), ('recall-channel', 61), ('recall', 61)].
- 10 years: frequent extra records on non-exact packets: [('old-handoff', 121), ('recall-channel', 121), ('recall', 121)].
- 15 years: frequent extra records on non-exact packets: [('old-handoff', 181), ('recall-channel', 181), ('recall', 181)].

### Track B and downstream reader

- [Track B case scores and exact metrics](track_b_retry/track_b_summary.json).
- EXT-DISC-01 matrix: {"Control_HardOnly": {"g1_pass_rate": 1.0, "leaks_and_stubs": 0, "rationale_recall": 0.35, "tight_safety_survival": 1.0}, "Disc_Full_eRST": {"g1_pass_rate": 1.0, "leaks_and_stubs": 0, "rationale_recall": 1.0, "tight_safety_survival": 1.0}, "Disc_NoSoftShed": {"g1_pass_rate": 1.0, "leaks_and_stubs": 0, "rationale_recall": 0.35, "tight_safety_survival": 1.0}, "Disc_SoftNoShed": {"g1_pass_rate": 1.0, "leaks_and_stubs": 0, "rationale_recall": 1.0, "tight_safety_survival": 0.6}}.
- Paired tests: {"Disc_Full_vs_B5_recall_ci": [0.65, 0.45, 0.85], "Disc_Full_vs_B5_recall_sign_p": {"n_discordant": 13, "p_value": 0.000244, "ties": 7, "wins_a": 13, "wins_b": 0}, "Disc_Full_vs_Control_HardOnly_recall_mcnemar": {"n01": 13, "n10": 0, "p": 0.000244}, "Disc_Full_vs_SoftNoShed_tight_mcnemar": {"n01": 8, "n10": 0, "p": 0.007812}}.
- Public telemetry: {"default_no_full_history_ms": {"p50": 110.855, "p95": 313.376, "p99": 454.316}, "embed_backend": "onnx:CUDAExecutionProvider", "heap_profile_enabled": false, "hf_to_regex_token_ratio_mean": 1.4938, "peak_python_heap_mb": null, "token_ratio_samples": 2000, "with_full_history_ms": {"p50": 171.915, "p95": 1107.04}}.

| Track B source | Trials | String hits at 512 | String hits at 2,048 |
|---|---:|---:|---:|
| eventqa_131072 | 500 | 0 | 0 |
| eventqa_65536 | 500 | 0 | 0 |
| eventqa_full | 500 | 0 | 1 |
| longmemeval_s* | 300 | 37 | 59 |
| ruler_qa1_197K | 100 | 95 | 99 |
| ruler_qa2_421K | 100 | 70 | 91 |

- EventQA row 7: 0/100 at 512, 0/100 at 2,048. The v2 single-chunk runner reported zero on both budgets.
- EventQA row 8: 0/100 at 512, 0/100 at 2,048. The v2 single-chunk runner reported zero on both budgets.
- EventQA row 9: 0/100 at 512, 0/100 at 2,048. The v2 single-chunk runner reported zero on both budgets.
- EventQA's prose chunks now fit into packets. Containment remains near zero under its full-string scorer. This outcome establishes neither semantic answer quality nor improved EventQA retrieval.
- Development retrieval policies: {'linear': [11, 22], 'none': [11, 22], 'duplicates': [11, 22], 'duplicates_with_coverage': [11, 22]}. Selected: linear.
- Reader closure=True, answerable=True: 6/8 correct.
- Reader closure=True, answerable=False: 0/4 correct.
- Reader closure=False, answerable=True: 6/8 correct.
- Reader closure=False, answerable=False: 0/4 correct.
- [Reader inputs, model hashes, citations and outcomes](workflow_retry.json).

[Supplementary full Care Ledger test log](careledger-full-tests.log).

### Inference and remaining gaps

- The long-chain target metric checks the plan and governing rule IDs. The exact metric also penalizes other context in the packet. Improvement in target recovery alone does not establish minimal packets.
- Compare CareMemory to the matched flat hybrid on the public suites to isolate changes visible under flat ingestion. Discourse effects are evaluated by the Track B ablations, whose fixture and workloads differ.
- A valid citation can quote a note that says a fact was never recorded. Strict reader scoring requires an explicit abstention for that question. Preserve the distinction when interpreting the pilot.
- Review the per-case and paired public results before attributing gains to a component. Ranking policy selection used authored development cases only. No calibration used the public abstention sets.

#### Trial-level reconciliation

- All 10,716 public CareMemory v3 trial outcomes match the CareMemory v2 archive, the matched v2 replay, and the matched flat hybrid control on the same case, budget, and metric. The long-horizon repair improved structured target recovery without changing these public outcomes.
- The full unit suites passed 43 CareMemory and 16 Care Ledger tests. Independent test authorship and clinical transfer were outside the evidence collected. E10 and CM-BUG-05 remain open. The independently authored holdout is still outstanding.
