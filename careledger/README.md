# `careledger`: Governed Relational Longitudinal Memory & Task Worker

Packaged Care Ledger implementation (`harness/`), Docker/PostgreSQL workspace (`compose.yaml`, `migrations/`), React review UI (`frontend/`), test suite (`tests/`), and frozen evaluation evidence (`evidence/`).

See the repository overview in [`../README.md`](../README.md) and architecture/results docs:
- [Care Ledger Results (`results.md`)](results.md) · [Failure Analysis (`findings.md`)](findings.md)
- [Architecture (`../docs/architecture.md`)](../docs/architecture.md) · [State Machines (`../docs/state-machines.md`)](../docs/state-machines.md) · [Evaluation (`../docs/evaluation.md`)](../docs/evaluation.md)

## Quick Start

From `careledger/` (or after `pip install -e ./careledger` from repo root):

```powershell
python -m unittest discover -s tests -v
python -m harness init
python -m harness evaluate
docker compose up --build
```
