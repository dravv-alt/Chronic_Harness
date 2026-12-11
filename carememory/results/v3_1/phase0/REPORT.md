# V3.1 Phase 0 preliminary evidence

The synthetic reproductions ran on the current checkout whose source is preserved in `current-source.zip` and hashed in `inventory.json`. The campaign source manifest differs for reader and workflow files. These results do not claim an exact replay of unavailable historical reader inputs or generations.

Run from the repository root with `PYTHONPATH=carememory/src;careledger` and `python scripts/v31_phase0_probe.py`. Results are in `p0-reproductions.json`.

| Probe | Observed | Proposed Phase 1 investigation and repair |
|---|---|---|
| Hard and soft cross-patient edges | Both returned the other patient's CSU ID | Validate ownership at relationship writes, inheritance and conflict paths, and fail closed on corrupt existing edges at read time. |
| Changed operation payload | A changed normalized value returned an idempotent replay | Hash the entire behavior-relevant request and validate replay authorization and erasure state. |
| Future-valid basis | The stale-basis check accepted a record whose valid interval starts later | Revalidate the present valid and recorded slices and authorization atomically at the mutation boundary. |
| Multi-record ingestion | A duplicate ID raised `IntegrityError` after one row persisted | Make the logical batch atomic and reconcile externally stored keys on rollback and recovery. |
| Audit | Changing a timestamp and removing the final row each passed verification | Bind timestamp and sequence in versioned audit records and verify against a separately protected checkpoint under an explicit threat model. |

Existing focused tests passed, 7 of 7, for `test_security_concurrency.py` and `test_phase5_ingest_concurrency.py`. Their pass does not cover the reproduced scenarios. No runtime repair was made.

Phase 0 remains incomplete. Consent-revocation and erased-record receipt replay, external key failure and process-crash recovery, relationship inheritance and extraction paths, source archive coverage beyond the inventory, resource measurements, scorecard command validation and independent corroboration of all reported metrics still require investigation. No managed erasure or audit-checkpoint guarantee is claimed.
