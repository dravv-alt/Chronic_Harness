# Extreme Extended Horizon Benchmark (`5y -> 10y -> 15y`)

- **Embed Backend**: `auto` (`active=onnx:CPUExecutionProvider`) | **Budgets**: `EXT-LH-01=800`, `EXT-LH-CLINICAL-01=700`
- **Care Ledger Included**: `True` (`elapsed=77.643s`)

## 1. `EXT-LH-01` Campaign Mirror (`60m / 120m / 180m`)

| Horizon | CSUs | `carememory` `believed_at` | `carememory` `assemble` (target / exact) | Day-0 Recall | Gov / Hist Tok (Ratio) | Mean / P95 Lat (ms) | `Care Ledger` Temporal Fail / Recalled / Gov Tok |
|---|---:|---:|---:|---:|---:|---:|---|
| **5y (`60m`, `1795d`)** | `364` | `120/120` | `120/120` / `59` | `True` | `80` / `8377` (`0.0095`) | `8.284` / `12.623` | `0/120` / `True` / `149->9148` |
| **10y (`120m`, `3595d`)** | `724` | `240/240` | `240/240` / `119` | `True` | `80` / `16657` (`0.0048`) | `11.401` / `18.318` | `0/240` / `True` / `149->18028` |
| **15y (`180m`, `5395d`)** | `1084` | `360/360` | `360/360` / `179` | `True` | `80` / `24937` (`0.0032`) | `13.997` / `22.906` | `0/360` / `True` / `149->26908` |

## 2. `EXT-LH-CLINICAL-01` Chronic-Care Multi-Year Governance & Baselines

| Horizon (Days) | CSUs | NSAID End Safe (`eRST / no_clos / B3 / B1 / B2`) | `eRST` HOLD | `no_clos` HOLD | `B3` HOLD | `B1` HOLD | `B2` HOLD | Multi-Epoch `asm` / `bel` | Del & Consent Safe |
|---|---:|---|---|---|---|---|---|---|---|
| **5y (`1825d`)** | `254` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **10y (`3650d`)** | `494` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
| **15y (`5475d`)** | `734` | `True/True/False/False/False` (Y2:`True`) | `True` (`697t`) | `True` | `False` | `False` | `False` | `4/4` / `3/3` | Del:`True` Rev:`True` |
