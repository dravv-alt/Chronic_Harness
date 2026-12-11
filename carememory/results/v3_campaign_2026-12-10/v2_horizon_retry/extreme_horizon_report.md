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
