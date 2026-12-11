# V3.1 local integrity validation

This pass addresses local ingestion, replay, temporal basis checks and audit verification. It uses synthetic records. The multi-tenant work item is deferred per the project owner's direction.

| Reproduction | Observed after the fix |
|---|---|
| A second extraction write fails | Opening the file-backed store again shows the original row and key set. The failed batch leaves no new record or key. |
| A process exits after provisioning its key and before committing | Restart reconciles the unreferenced key in the database-owned sidecar. A previously committed record remains decryptable. The test covers process exit after key persistence. |
| The same operation ID is retried with a changed payload | The full request fingerprint rejects the retry. Identical requests replay while eligible. Replays after revocation or erasure are rejected. Legacy receipts without a full fingerprint return an explicit error. |
| An observation depends on evidence that becomes valid later | The write returns `STALE_BASIS` and appends no observation. Present write eligibility and access to historical records remain distinct. |
| Audit timestamp changes or the trusted checkpoint row disappears | Versioned audit entries bind sequence and timestamp. Verification detects missing checkpoint rows when supplied an independently retained sequence and digest. Existing historical entry hashes remain verifiable. |

Use the existing application-owned default SQLite key sidecar for the tested restart recovery. Shared/custom key paths, unmanaged copies, power-loss durability, automatic custody of audit checkpoints and comprehensive execution-authority enforcement remain outside the verified scope. Audit verification of a suffix can establish chain continuity. Detection of deletion of an unanchored tail requires a retained checkpoint covering that tail.

## Local evaluation

The internal parity command used the cached ONNX CUDA provider. The extreme-horizon command used `--embed-backend auto` and fell back to ONNX CPU when its process could not load the CUDA provider. These runs establish correctness on the included workloads. They do not establish comparative timing.

| Check | Result | Artifact |
|---|---:|---|
| INT-SYN at 256, 512, 1,024 and 2,048 | 64/64 at each budget. Zero detached or leaked items in the recorded synthetic trials. | [Trial rows](parity/trials.csv) |
| Access, conflict, audit and deletion | 96/96, 24/24, 8/8, 32/32 | [Governance](parity/governance.json) |
| Short horizon and streaming | 84/84 and 11/11 | [Horizon](parity/long-horizon.json), [streaming](parity/streaming.json) |
| HA-02 at 512 | 56/56 | [Healthcare analogues](parity/public-memory/analysis/health_comparative.json) |
| Extreme horizon assembly target, exact packet and direct belief | 720/720, 357/720, 720/720 | [Extreme horizon rows](horizon/extreme-long-horizon.json) |

The extreme-horizon JSON SHA-256 is `39787cc65dd9aa472d42ecc48ab5f2e845dce2d0f3c28f62c2a58be92cb7439d`. These application-level evaluations ran before the startup orphan-key reconciliation change. The file-backed restart case is checked by the focused test suite. The public and independent holdout campaigns remain pending.

All 48 CareMemory tests passed, including the five added regression cases. All 16 Care Ledger tests passed during this validation.

Run the following from the repo root with `PYTHONPATH=carememory/src;careledger` and offline model loading. Set the output directories to fresh paths for a new run.

```powershell
python -m pytest -q -p no:cacheprovider carememory/tests
python -m unittest discover -s careledger/tests
python -m carememory.eval.orig_benches --stage internal --cache .runtime/public-memory --output-dir "$RunRoot/parity"
python -m carememory.eval.extreme_horizon --years 5 10 15 --parity-budget 800 --clinical-budget 700 --checkpoint-stride 1 --embed-backend auto --output-dir "$RunRoot/horizon"
```

## Local reader isolation

The existing Llama 3.2 1B snapshot ran on CUDA. With grouped questions, actual retrieval and the complete-evidence oracle each returned every supplied note and scored 6/8 supported answers and 0/4 correct abstentions. One actual batch used null evidence IDs with non-null excerpts. The complete-evidence arm avoided that malformed response but mixed up the order of the two access answers. Both arms used verbatim excerpts about an unrecorded value as answers. The evaluator records packet IDs, exact prompts and raw responses in [reader-isolation.jsonl](reader-isolation.jsonl). Its SHA-256 is `9fbbb951c4d5de51b9bdb354954c1c3e17c1393109c4eefa297428de1dab338a`.

The four histories are reused development cases. The results do not establish an independent abstention rate. CM-BUG-05 remains open for the downstream reader.

The one-question variant kept the same model, evidence and output contract. The model returned invalid output on all 24 calls. For example, it returned three excerpts for a single schedule question. This variant was rejected. Raw results are in [reader-single-question.jsonl](reader-single-question.jsonl), SHA-256 `838e2170c3bd9452734ee2469df090567b3ff8bae7b242ce4f6991328d1ed5e1`.

## Structured abstention

Call `MemoryGateway.assemble(..., requested_slots=["follow_up:format", "follow_up:time"])` when the caller knows which fields are required. Consume the returned `sufficiency` assessment. It reports `supported`, `partial`, `insufficient` or `undetermined`, and includes evidence IDs for supported values. A note can remain in the packet even when it lacks the requested value. The assessment covers the packet. Budget elision, restricted context and conflicting values can leave the result undetermined.

The regression checks cover complete and partial support, an unrecorded value in a relevant note, a budget too small for the evidence, and conditional extraction without a supplied normalized value. These checks establish structured behavior on the tested cases. Open-ended questions still use the existing reader.
