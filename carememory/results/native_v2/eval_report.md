# eRST-GraphRAG (`carememory`) Multi-Seed Evaluation Report

- **Freeze SHA-256**: `a6140647fe22b04ff4beb016691c2daadca3c11bcde13d4f0d27c0cff69da65d` (`verified=True`)
- **Disjoint Dev Seeds**: `[100, 101, 102, 103, 104]` | **Sealed Seeds**: `[200, 201, 202, 203, 204]` | **Budget**: `700` tokens

## Sealed Trajectory Fidelity Across Noise Scales (Mean, Bootstrap 95% CI)

| Noise | `eRST` Bundle / Decision | `eRST_no_closure` Bundle / Decision | `B3` Filtered RAG Bundle / Decision | `B1` Chunked RAG Bundle / Decision | `B2` Rolling Summary Bundle / Decision | `eRST vs B3` Sign-Test p |
|---:|---|---|---|---|---|---|
| 0x | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `0.6667` | `1.0` |
| 10x | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `0.6667` | `1.0` |
| 100x | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `1.0` / `1.0` | `0.2` / `0.0667` | `1.0` |

## Phase 1 Oracle vs. Phase 2 Extractors (`10x` Noise, Sealed)

| Mode | `eRST` Bundle Rate | `eRST` Decision Acc | Revision Acc | Conflict Recall | Rejected Events/Seed |
|---|---:|---:|---:|---:|---:|
| `oracle` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0` |
| `rules` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0` |
| `slm` | `0.8667` | `0.8667` | `1.0` | `1.0` | `0.4` |
