# Memory and task architecture

The unit presented to a reasoning agent is a documented assertion plus its required evidence. The unit resumed by the worker is a task linked to a specific instruction version. The unit inspected by a reviewer is a decision receipt. Each has a stable identifier, so a reviewer can follow a task back to its triggering version after later visits change the record.

```mermaid
flowchart LR
  UI[Coordinator and reviewer] --> API[Patient-scoped API]
  Agents[Triage, monitoring, coordination] --> API
  API --> M[Temporal memory and access checks]
  M --> DB[(PostgreSQL)]
  Clock[Simulated clock] --> W[Durable task worker]
  W --> M
  W --> O[Simulated outbox]
  M --> A[Audit receipts]
  QA[Synthetic stream and hidden oracle] --> E[Paired evaluation]
  E --> M
```

## Representation and authority

| Record | Meaning and invariant |
|---|---|
| Assertion | A source role asserted a typed claim about one synthetic patient. Each assertion carries effective day, recorded day, category and source event ID. |
| Revision | A documented instruction points to the version it supersedes. A version is visible at effective day E and knowledge day K only after both cutoffs are satisfied. Current heads are reconstructed from qualifying revision edges. |
| Governing evidence | A primary condition and zero or more extra qualifiers attach to an instruction. A time-limited documented exception overrides only the primary block through its inclusive end day. Other required conditions continue to apply. |
| Report | A quotation may identify the instruction it references. If that version is obsolete, ingestion opens a discrepancy in the same transaction. A corroborating report about the current version does not open one. |
| Task | The trigger version identifies one follow-up. The patient, coordination purpose, owner and trigger determine its authority. The row holds due day, status, attempt and lease. |
| Grant and receipt | The server binds a credential to a patient, role, purpose, allowed categories and grant version. A receipt identifies the actor, operation, policy version, source references, simulated day and real execution time. |
| Last delivered version | A live governed read checkpoints the instruction version delivered to each role for each revision chain. The reviewer can see which role last received a superseded version. Historical inspection and experimental baseline replays leave that checkpoint untouched. |

PostgreSQL keeps these records and the outbox in one transaction domain. Per-patient advisory locks serialize conflicting writes and task completion. Independent patients may progress concurrently. File-backed SQLite uses an immediate transaction for portable tests. A temporal index supports PostgreSQL history queries; a partial GIN index searches available text. The evaluator and candidate ordering use BM25 over visible records. The current implementation still materializes the eligible patient snapshot in process. Its latency and memory requirements at population scale remain unmeasured.

## Long-horizon reads

1. Authenticate the patient-scoped role and check its current grant, including for a historical query.
2. Reconstruct the assertion set at the two requested dates. An earlier effective date on a newly recorded correction cannot change what the system believed before that correction arrived.
3. Rank visible evidence for the topic. For documented instructions, consider current versions and any matching governing evidence. An explicit current-state overview is available through the query mode.
4. Collect the primary condition, every additional requirement, and the time bounds of documented exceptions. If any required reference is inaccessible, withhold the entire claim.
5. Measure the serialized evidence using a fixed word-and-punctuation tokenizer. Fit whole bundles into the requested budget, reusing evidence shared by multiple instructions. Return evidence IDs, roles, dates, relationship references and a decision ID.

**Guarantee boundary.** For typed, admitted relationships, the governed query returns an instruction only with all its available required evidence, within the measured evidence budget. This guarantee depends on the input actually declaring the relationships. Free text can contain an unmodeled exception. The system cannot independently establish clinical truth or discover every omitted condition. The budget applies to serialized evidence and excludes HTTP transport, decision metadata and any external model prompt.

## Long-horizon work

A worker claims a due task and persists a lease in one transaction. In a second transaction it verifies the attempt number and rereads the current grant, instruction head, governing conditions, time-limited exceptions and unresolved conflicts. Advancing simulated time never bypasses these checks.

| Outcome | Reason |
|---|---|
| Completed | The worker verifies the task and writes one uniquely keyed simulated outbox row in the same transaction. |
| Cancelled | A later documented instruction superseded the triggering version. A replacement with its own due day receives its own task. |
| Waiting | Access was withdrawn, evidence became unavailable, a condition blocks execution, or a discrepancy needs review. Restored grants or a reviewer resolution can requeue eligible work. A changed clinical condition is documented through a revised instruction and evidence. |
| Recoverable lease | After a crash a worker can reclaim expired work. An older attempt cannot complete the newer lease. |

Outbox rows represent simulated effects. Sending real SMS, email, device commands, or clinical orders would require a separately evaluated delivery and authorization boundary.

## Role and retention policy

| Identity | Purpose | Accessible categories and actions |
|---|---|---|
| Triage | Intake | Submit reports, inspect authorized reports and complete schedule evidence. |
| Monitoring | Monitor | Record observations and governing conditions. Retrieve permitted monitoring evidence. |
| Coordination | Follow-up | Read schedules and authorized governing evidence. Resume through the worker under the current grant. |
| Reviewer | Review | Inspect authorized synthetic histories and audit decisions, record revisions, resolve discrepancies, manage grants and retention. |

Application reads enforce the grant before returning payloads. A restricted governing item can also make an otherwise visible instruction unavailable. The browser comparison is a reviewer-only experiment that intentionally displays a weaker retrieval baseline under the coordination grant.

Restriction excludes a source from retrieval immediately. Deletion removes its stored text, content hash and blocking value, withdraws linked quotations, and leaves structural identifiers to prevent deleted current versions from making superseded versions appear current again. A dependent instruction with missing governing evidence becomes ineligible for retrieval and execution. Category operations cover existing records in that category. Expiry runs when the simulated clock advances. Task and outbox records store references; audit receipts retain identifiers and decisions without source text. Use synthetic, content-free identifiers.

These mechanisms demonstrate purpose limitation, bounded access, reviewable authorization and targeted application-level erasure. They do not establish regulatory certification or physical erasure from PostgreSQL pages, WAL, backups, browser memory, downloaded evidence, or previously transmitted responses. A human reviewer is a privileged synthetic-data operator. The local host, database administrator and key store are trusted.

## Position against prior work

Graphiti provides temporal graph primitives and fact invalidation. We used a relational store because revisions, grants, leases, and the outbox need an easily testable transaction boundary on one machine. LangGraph persistence informed durable handoffs. This worker checkpoints typed task state and reloads evidence and permissions on resume. [Graphiti](https://help.getzep.com/graphiti/getting-started/overview) · [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

The dual-stream healthcare reconciliation architecture motivates preserving reports alongside documented records. Here a structured reference to an obsolete instruction opens a reviewer-visible discrepancy. The proposed contribution to evaluate is the combination of temporal reconstruction, mandatory governing evidence, role scope and durable task revalidation under a measured budget. Comparative superiority over these published systems has not been tested. [Healthcare reconciliation architecture](https://proceedings.mlr.press/v340/pugh26a.html)
