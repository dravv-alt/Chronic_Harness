# `carememory`: eRST-GraphRAG Governed Longitudinal Memory

Standalone research implementation of the eRST-GraphRAG (discourse-graph Clinical Statement Unit memory with hard-constraint bundle closure) chronic-care coordination architecture described in [LongitudinalMemory_Chronic-CareAgents_ImplementationPlan.md](file:///c:/Users/bhavv/OneDrive/Desktop/Dravvya(4th%20Sem)/Projects/ChronicDiseaseHarness/docs/LongitudinalMemory_Chronic-CareAgents_ImplementationPlan.md).

> **Scope & Limitations**
> - **Synthetic data only**: Patient IDs (`SYN-*`), clinical directives, vitals, and conflicting notes are seeded synthetic benchmarks and provide no medical advice or regulatory certification.
> - **Demonstration-grade crypto & storage**: Uses SQLite (`PRAGMA secure_delete=ON`, `VACUUM`) with per-CSU AES-256-GCM keys held in a separate `.keys.json` store; SQLite OS page caches are demonstration-grade rather than forensic-grade.
> - **Additive isolation**: Lives strictly under `carememory/` with zero modifications to existing repository components.

## Quick Start

From `carememory/`:

```powershell
$env:PYTHONPATH = "src"
pytest -v
python -m carememory.gen.build --seed 1234 --output data/generated
python -m carememory.eval.run --dev-seeds 100 101 102 103 104 --sealed-seeds 200 201 202 203 204 --output results
streamlit run src/carememory/ui/app.py
```
