# CareMemory V3.1 local task report

**Scope.** This report covers the implementation requested before the user left home and the structured abstention fix completed in the follow-up. The starting Git revision was `0cbe898`. Earlier V3 campaigns, archive commits and preliminary Phase 0 findings provide context for the comparison. The local implementation applies to a synthetic, single-installation harness. Multi-tenant work was excluded at the user's direction.

## Applied fixes and results

| Fix | Before | Applied behavior and observed result |
|---|---|---|
| Atomic extraction ingestion | A second write could raise `IntegrityError` after the first write committed. | Reference resolution and the proposal's writes now use one transaction. A failed batch rolls back its rows and newly provisioned keys. The file-backed regression starts with an existing record, forces a second-write duplicate-ID error, reopens the store and finds exactly the original record and key set. A rejected stale proposal rolls back and writes a separate denial audit entry. The duplicate-ID test establishes rollback. |
| Key-store recovery after a process exits | An abrupt exit between key persistence and database commit could leave an unreferenced key in the default sidecar. | Startup checks the database-owned sidecar against database references. A child process exits with code 73 after provisioning a key inside a transaction. Restart preserves the original key and decrypts the previously committed record. This test covers an abrupt process exit at that point with the default local key path. |
| Idempotent operation fingerprints | Reusing an operation ID with a different normalized value could replay the first receipt. | The versioned fingerprint includes the payload, actor and purpose, explicit record ID, provenance, edges, and the existing operation fields. The test confirms that an identical request replays and a different value under the same ID raises an idempotency conflict. Old receipts without a complete fingerprint return an explicit error. |
| Replay after consent revocation or erasure | The replay path could return a receipt without consulting the stored record's status or current revocation state. | A sensitive record's replay goes through the consent decision and an erased record's receipt is unavailable. The test replays successfully under a grant, then gets a rejection after revocation and again after erasure. |
| Future-valid and stale evidence | The optimistic basis check could accept a record whose valid interval started after the proposed write's effective time. | The check requires active state and applicable valid and recorded times. The regression confirms `STALE_BASIS` and no dependent observation. This verifies the tested write boundary, with comprehensive operational authority still pending. |
| Audit integrity | Changing an audit timestamp passed verification. Removing the tail also passed with the surviving prefix intact. | New entries bind sequence and timestamp to the hash. The verifier accepts a trusted sequence and digest supplied by the caller. The regression rejects timestamp modification and a missing checkpoint row. Legacy entries retain their original verification format. Tail removal detection requires a separately retained checkpoint covering that tail. |
| Structured evidence sufficiency | The older packet helper exposed limited status information and a caller assembling a packet received no explicit assessment of requested fields. | `MemoryGateway.assemble` accepts optional `requested_slots` and returns a packet-level assessment with values, evidence IDs and unresolved fields. A relevant note about an unrecorded arrival time stays in the packet. The gateway returns the documented format, withholds the time and marks the combined result partial. The regression also covers fully supported, insufficient and budget-undetermined cases and requires governed closure for the structured entry point. |
| Conditional extraction | A branch used the first 48 characters of a conditional instruction as a fallback normalized value. | The branch now preserves a missing normalized value unless the input supplies it explicitly. The regression confirms that conditional prose alone produces no normalized value. |

The applied code is in [ingestion](../carememory/src/carememory/ingest/validate.py), [key storage](../carememory/src/carememory/store.py), [operation replay](../carememory/src/carememory/revision.py), [basis validation](../carememory/src/carememory/conflicts.py), [audit verification](../carememory/src/carememory/audit.py), [gateway](../carememory/src/carememory/gateway.py), [packet assessment](../carememory/src/carememory/models.py) and [rules extraction](../carememory/src/carememory/ingest/rules.py). The seven new tests are in [local integrity tests](../carememory/tests/test_v31_local_integrity.py) and [structured abstention tests](../carememory/tests/test_structured_abstention.py).

## Verification

The completed internal and extreme-horizon runs used local cached models and synthetic records. Internal parity used ONNX CUDA. The extreme-horizon process fell back to ONNX CPU when CUDA failed to load. The larger runs preceded the startup key-reconciliation and structured-abstention changes. The current test suite covers both changes directly. The run artifacts support correctness at the measured workload and budget.

| Check | Result |
|---|---:|
| CareMemory tests on the implementation including structured abstention | 50 passed, including all seven new tests |
| Care Ledger tests | 16 passed |
| INT-SYN at 256, 512, 1,024 and 2,048 regex units | 64/64 each. Zero detached or leaked items in these trials. |
| INT-GOV access, conflict, audit and deletion | 96/96, 24/24, 8/8 and 32/32 |
| Short-horizon and streaming checks | 84/84 and 11/11 |
| HA-02 at 512 | 56/56 governed cases |
| Extreme-horizon target evidence, exact packet and direct historical belief | 720/720, 357/720 and 720/720, respectively |

The [raw internal and horizon artifacts](../carememory/results/v3_1/local_integrity/REPORT.md) include the per-query results and reproduction commands. The extreme-horizon JSON SHA-256 is `39787cc65dd9aa472d42ecc48ab5f2e845dce2d0f3c28f62c2a58be92cb7439d`.

## Open-ended abstention

The cached Llama 3.2 1B reader ran on CUDA with the same four development histories in both arms. Actual retrieval and the complete-evidence comparison each supplied every note. The grouped reader answered **6/8** answerable questions and correctly abstained on **0/4** in each arm. The raw responses show that the model quoted evidence saying a value was unrecorded as if it answered the question. One grouped actual response was malformed, and the complete-evidence arm swapped two answers in another case.

The single-question experiment produced **24/24 invalid calls** under the existing response contract. Some responses returned several excerpts for one question. This variant remains an evaluator experiment. The results support a reader/response-contract failure on these fixtures. **CM-BUG-05 remains open for arbitrary free-form questions.** The structured fix applies when the caller supplies canonical evidence fields. [Grouped reader trace](../carememory/results/v3_1/local_integrity/reader-isolation.jsonl) · [Single-question trace](../carememory/results/v3_1/local_integrity/reader-single-question.jsonl)

## Delivery state and remaining limits

- `56d7ae7` contains the initial ingestion and key rollback implementation. The later audit, replay, basis, startup recovery, structured abstention, regression tests and new evidence files are in the working tree. I initiated a Git approval prompt during the unattended period after being asked to proceed without waiting. The remaining changes stayed in the workspace after that.
- Recovery was verified for a process exit after key persistence using the default local sidecar. Custom/shared key stores, external copies and power-loss durability lack verification in this pass. Audit checkpoint custody is the caller's responsibility.
- The 10,716-trial public comparison and independent sealed holdout have no new results for this implementation. The historical benchmark ledger has received no entry for this local pass. The structured tests and reader fixtures provide targeted checks, with generalization still unmeasured.
