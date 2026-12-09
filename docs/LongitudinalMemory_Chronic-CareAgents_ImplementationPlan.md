# Governed Longitudinal Memory for Chronic-Care Agents

Architecture and implementation plan for the eRST-GraphRAG chronic-care variant. Prepared for Dravvya.

## 0. Read this first

- Assumption: this plan applies eRST-GraphRAG (discourse-graph memory with hard-constraint closure) to the chronic-care problem statement. Synthetic data only. Nothing here is clinical advice or a compliance claim.
- Status: design only. Every code block is an untested skeleton, written to be run and fixed rather than trusted.
- Two deliberate changes from the earlier dossier. First, SQLite is the system of record and graph traversal runs in Python; Kùzu becomes an optional later swap. Second, ingestion starts with oracle annotations from the generator, and the SLM extractor arrives later as an ablation. Both cut risk and isolate confounds.
- Do not port get\_compact\_context from the dossier prototype. Its closure query returns every hard-relation satellite in the database whether or not it is attached to a retained nucleus. The closure below is anchored to the retained set.

## 1. Thesis and the five decisions that carry everything

Thesis: a chronic-care record is a graph of statements bound by typed dependencies, not a pile of text. If the dependencies are first-class and retrieval moves in whole bundles, then a fact cannot travel without what governs it (P1), revision becomes an append that closes an interval instead of an overwrite (P2), and access, conflict, deletion and audit all become operations on the same graph (P3 to P6).

1. Unit of memory: the Clinical Statement Unit (CSU). One proposition with a kind, a slot, a nuclearity, a sensitivity category, an authority level, an encrypted payload and two time intervals.
2. Time: bitemporal. Valid time is when the statement was clinically true. Transaction time is when the system learned it. The PS question “what did we believe then” is a transaction-time as-of query. “What was true then” is a valid-time query. Keep both.
3. Retrieval unit: the bundle, meaning the connected component of a seed over hard edges, valid at the query time. Bundles are atomic: included whole, or replaced by an explicit elision marker.
4. Access: one gateway, one policy decision point, decisions compiled into SQL filters so forbidden rows never leave the database, plus governance stubs for the case where a governor is outside an agent’s scope.
5. Deletion: crypto-shredding of the payload plus a structural tombstone that keeps ids, edges and intervals, so the rest of the record keeps its shape.

Alternatives considered and rejected (this answers O1):

| Choice | Rejected alternative | Why rejected |
| --- | --- | --- |
| CSU graph with typed hard edges | Chunked notes in a vector store with metadata | Metadata cannot express exception-of-exception chains, and top-k retrieval separates a fact from its condition by construction |
| Bitemporal versions | Latest-wins overwrite | The PS names this unsafe: clinical truth is not the most recent statement |
| Bitemporal versions | Valid-time only | Cannot answer what the system believed on a past date |
| Crypto-shred plus tombstone | Row deletion | Leaves dangling edges and silently changes what governs dependents |
| SQLite plus Python traversal | Graph database from day one | Bundles are small bounded components, so a Python walk suffices and cuts dependencies |

## 2. System architecture

```
 Agents (black boxes): Triage | Monitoring | Decision-support
        |  observe() assemble() propose_revision() request_delete()
        v
 +------------------- Memory Gateway (the only door) -------------------+
 |  identify agent and role -> check purpose -> policy decision point    |
 |  every call, allowed or denied, writes a hash-chained audit entry     |
 +---+-----------+-------------+--------------+-----------------+--------+
     |           |             |              |                 |
  Ingestion   Revision     Conflict       Context           Retention
  rules+SLM   engine       detector       assembler         and deletion
     |           |             |              |                 |
 +---v-----------v-------------v--------------v-----------------v--------+
 | SQLite: csu, edge, conflict, consent, audit | keys in a separate file |
 | derived indexes: FTS5, embeddings (fastembed, numpy), summaries        |
 +------------------------------------------------------------------------+
```

Rules of the architecture: agents never touch storage directly. Every derived index and summary records which CSUs it came from, so deletion can purge it. Roles and consents are data (YAML and tables), so a compliance reviewer can read them without reading code.

## 3. Data model

Kinds: order, medication, observation, diagnosis, contraindication, exception, authorization, plan, note, device\_reading, claim (patient-reported).

Relations. Direction convention: src is the governor, dst is the governed.

- Hard, travel with the nucleus: CONDITION\_ON, EXCEPTION\_TO, AUTHORIZED\_BY, CONTRAINDICATES, BASED\_ON.
- Temporal, handled by validity and never traversed as governors: SUPERSEDES, CORRECTS, RETRACTS.
- Soft, droppable under budget: ELABORATES, BACKGROUND, CAUSE.

Force-promotion rules, applied before any model sees the text: any order, medication change, adverse reaction, contraindication, allergy or diagnosis revision is a Nucleus. Any condition, exception or authorization linked to one is a hard Satellite.

Conditions are machine-checkable. The payload carries observable, operator, threshold and unit. The assembler attaches a condition witness: the latest valid reading of that observable. The agent therefore sees the condition and its current status together, not just the condition text.

Slot key: a normalized string such as med:lisinopril:status or dx:primary:ckd\_stage. At most one valid CSU per slot per authority tier. A violation opens a conflict record instead of overwriting.

Edge inheritance on supersession: when a governor or governed CSU is superseded, the revision engine copies its hard edges to the new version in the same transaction. Without this rule a revised condition silently detaches from its order, which is the exact failure the PS describes.

Schema (SQLite). Only valid\_to and tx\_to are ever mutated, and each mutation is logged in the audit chain.

```sql
PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON;
CREATE TABLE csu(
  csu_id TEXT PRIMARY KEY, patient_id TEXT NOT NULL,
  kind TEXT NOT NULL, slot TEXT,
  nuclearity TEXT NOT NULL CHECK(nuclearity IN ('N','S')),
  sensitivity TEXT NOT NULL DEFAULT 'general',
  authority INTEGER NOT NULL DEFAULT 2,
  payload_enc BLOB, key_id TEXT, text_hmac TEXT,
  author_agent TEXT NOT NULL, basis_ids TEXT, derived_from TEXT,
  valid_from TEXT NOT NULL, valid_to TEXT,
  tx_from TEXT NOT NULL, tx_to TEXT,
  state TEXT NOT NULL DEFAULT 'active'
    CHECK(state IN ('active','needs_review','tombstoned')));
CREATE TABLE edge(
  src TEXT NOT NULL REFERENCES csu(csu_id),
  dst TEXT NOT NULL REFERENCES csu(csu_id),
  rel TEXT NOT NULL, hard INTEGER NOT NULL,
  tx_from TEXT NOT NULL, tx_to TEXT,
  PRIMARY KEY(src,dst,rel,tx_from));
CREATE TABLE conflict(
  conflict_id TEXT PRIMARY KEY, patient_id TEXT NOT NULL,
  kind TEXT NOT NULL, csu_a TEXT, csu_b TEXT,
  status TEXT NOT NULL DEFAULT 'open',
  opened_tx TEXT NOT NULL, resolved_tx TEXT);
CREATE TABLE consent(
  consent_id TEXT PRIMARY KEY, patient_id TEXT NOT NULL,
  purposes TEXT NOT NULL, sensitivities TEXT NOT NULL,
  granted_tx TEXT NOT NULL, expires_tx TEXT, revoked_tx TEXT);
CREATE TABLE audit(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
  body TEXT NOT NULL, prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL);
CREATE INDEX csu_patient ON csu(patient_id, kind, slot);
CREATE INDEX edge_src ON edge(src);
CREATE INDEX edge_dst ON edge(dst);
CREATE VIRTUAL TABLE csu_fts USING fts5(csu_id UNINDEXED, body);
```

## 4. Revision semantics (P2)

Never update text. A revision inserts a new CSU, sets valid\_to on the old one to the revision’s effective clinical time, sets tx\_to on the old row, adds a SUPERSEDES edge, inherits hard edges, and writes one audit entry.

Three queries, kept separate on purpose:

- current\_belief(patient, now): rows with valid\_to null and tx\_to null.
- true\_at(patient, t): valid interval contains t, using today’s knowledge.
- believed\_at(patient, tau): rows whose transaction interval contains tau, filtered to what was current then. This is the PS “what did we believe then” query.

Cascade rule: when a diagnosis or condition is superseded, every CSU that is BASED\_ON or CONDITION\_ON it moves to needs\_review. It is not auto-invalidated, because a clinician may still want the order. Contexts show needs\_review items with a visible marker.

Authority, not recency, decides collisions: clinician (3) over device or coordinator (2) over patient-reported (1). Equal authority with incompatible content opens a conflict. Patient-reported statements enter as claim CSUs with provenance and are compared against clinical slots, never written over them.

## 5. Context assembly and the closure guarantee (P1, P7)

Guarantee G1, fact-with-governance or nothing. For a call at clinical time t and as-of transaction time x, let U be the set of CSUs the assembler includes as content.

1. For every u in U, every CSU reachable from u over hard edges, valid at (t, x) and inside the agent’s entitlement, is also in U.
2. Every governor outside the agent’s entitlement is represented by a governance stub attached to u.
3. If a bundle cannot be included whole under the token budget, none of its members appears as content, and the context carries an elision marker naming the bundle id and size.
4. Superseded CSUs never appear as current content.
5. Every open conflict touching a bundle in U is attached.

Checker: verify\_closure(manifest) recomputes bundles from the database independently of the assembler and asserts G1 line by line. A third party can run it against any manifest, which satisfies the O4 requirement to state the guarantee precisely enough to check.

Assembly steps:

1. Candidate seeds: policy-filtered hybrid search (FTS5 BM25 plus bge-small embeddings) over valid CSUs.
2. Pinned seeds added regardless of query: allergies, contraindications, open conflicts.
3. Expand each seed to its hard bundle at (t, x). Oversized bundles become elisions.
4. Apply policy per CSU (allow, redact, deny). Insert governance stubs where a governor is denied.
5. Attach condition witnesses and open conflicts.
6. Merge overlapping bundles, score by relevance, recency and clinical priority, pack greedily under the budget, pinned first.
7. Render compact text with stable ids and provenance. Emit the manifest and write it to the audit chain.

```python
from collections import deque

# set db.row_factory = sqlite3.Row before use
def valid_at(r, t, x):
    return (r['valid_from'] <= t and (r['valid_to'] is None or t < r['valid_to'])
            and r['tx_from'] <= x and (r['tx_to'] is None or x < r['tx_to']))

def hard_bundle(db, seed, t, x, max_nodes=64):
    seen, q = {seed}, deque([seed])
    while q:
        cur = q.popleft()
        rows = db.execute(
            'SELECT src, dst FROM edge WHERE hard=1 AND (src=? OR dst=?) '
            'AND tx_from<=? AND (tx_to IS NULL OR ?<tx_to)', (cur, cur, x, x)).fetchall()
        for s, d in rows:
            nxt = d if s == cur else s
            if nxt in seen:
                continue
            r = db.execute('SELECT * FROM csu WHERE csu_id=?', (nxt,)).fetchone()
            if r and valid_at(r, t, x):
                seen.add(nxt)
                q.append(nxt)
                if len(seen) > max_nodes:
                    return None   # oversized: caller emits an elision marker
    return seen

def assemble(gw, agent, purpose, patient, query, t, x, budget):
    seeds = gw.search(agent, purpose, patient, query, t, x, k=40)
    pinned = gw.pinned_seeds(patient, t, x)
    bundles, elided = [], []
    for seed in dict.fromkeys(pinned + seeds):
        b = hard_bundle(gw.db, seed, t, x)
        if b is None:
            elided.append((seed, 'oversized'))
            continue
        view = gw.apply_policy(agent, purpose, patient, b)   # allow, redact, deny, stubs
        if not view.denied_all:
            bundles.append(view)
    chosen, used = [], 0
    for b in sorted(merge_overlapping(bundles), key=lambda b: (-b.pinned, -b.score / b.tokens)):
        if used + b.tokens <= budget:
            chosen.append(b)
            used += b.tokens
        else:
            elided.append((b.root, 'budget'))
    manifest = build_manifest(agent, purpose, patient, t, x, chosen, elided)
    gw.audit(agent, 'assemble', manifest)
    return render(chosen, elided), manifest
```

Compression (P7) is measured as tokens(assembled) divided by tokens(full history), reported as a curve against fidelity. Report the tradeoff, not a single flattering point.

## 6. Governance: access, conflicts, audit (P3, P4, P6)

Access decision = role, intersected with purpose, intersected with active consent, intersected with minimum-necessary detail level. Roles live in YAML:

```yaml
roles:
  triage:
    purposes: [intake, escalation]
    kinds: [observation, claim, diagnosis, medication, contraindication, note]
    deny_sensitivity: [mental_health, reproductive, hiv]
    detail: {note: summary, diagnosis: full, medication: full}
  monitoring:
    purposes: [anomaly_check]
    kinds: [observation, device_reading, order, medication, contraindication]
    deny_sensitivity: [mental_health, reproductive, hiv]
    detail: {order: full, note: none}
  decision_support:
    purposes: [medication_review, care_planning]
    kinds: all
    deny_sensitivity: [hiv]
    detail: {default: full}
```

```python
from dataclasses import dataclass

@dataclass
class Decision:
    effect: str            # allow | redact | deny
    rule_ids: list
    consent_id: str | None
    reason: str

def decide(role, purpose, csu, consents, now):
    if purpose not in role['purposes']:
        return Decision('deny', ['R-PURPOSE'], None, 'purpose not permitted for role')
    if role['kinds'] != 'all' and csu['kind'] not in role['kinds']:
        return Decision('deny', ['R-KIND'], None, 'kind outside role scope')
    if csu['sensitivity'] in role.get('deny_sensitivity', []):
        return Decision('deny', ['R-SENS'], None, 'category barred for role')
    cid = None
    if csu['sensitivity'] != 'general':
        c = next((c for c in consents
                  if purpose in c['purposes'] and csu['sensitivity'] in c['sensitivities']
                  and c['granted_tx'] <= now
                  and (c['expires_tx'] is None or now < c['expires_tx'])
                  and c['revoked_tx'] is None), None)
        if c is None:
            return Decision('deny', ['R-CONSENT'], None, 'no active consent for category and purpose')
        cid = c['consent_id']
    level = role['detail'].get(csu['kind'], role['detail'].get('default', 'full'))
    if level == 'none':
        return Decision('deny', ['R-DETAIL'], cid, 'no detail permitted for this kind')
    if level in ('existence', 'summary'):
        return Decision('redact', ['R-DETAIL'], cid, 'reduced detail level')
    return Decision('allow', ['R-ALLOW'], cid, 'within role, purpose and consent')
```

Enforcement is two-layered. The gateway compiles the role into a SQL WHERE clause so forbidden rows are never read. It then runs decide() on every returned row as a second check. Any disagreement between the two is logged as a policy bug, and that invariant is itself a test.

Governance stubs resolve the tension between P1 and P3. When a governor is outside an agent’s scope, the governed fact is delivered with a stub: a governing constraint exists and is outside your scope, escalate before acting. The stub reveals existence only. Per-category setting: for the most sensitive categories, withhold the governed fact as well. Document the leakage tradeoff in the failure analysis.

Conflict detection, three mechanisms. Conflicts are first-class nodes, never auto-resolved.

1. Slot collision at write time: same slot, same authority tier, incompatible values, both valid.
2. Stale basis at write time: every write names basis\_ids. If any basis is no longer valid, the gateway opens a conflict and returns STALE\_BASIS with the superseding ids. This is optimistic concurrency applied to clinical beliefs.
3. Interpretation conflict: two agents assert incompatible CSUs. Detected from an incompatibility table in the generator ontology, with an optional SLM check as an ablation.

An open conflict is attached to every assembly touching an involved bundle and appears in a clinician queue. Closing it requires a clinician-authority resolution CSU.

Audit. Append-only, hash-chained, ids only, never content, so deletion never forces an audit rewrite.

```python
import hashlib, json

def audit_append(db, ts, entry):
    row = db.execute('SELECT entry_hash FROM audit ORDER BY seq DESC LIMIT 1').fetchone()
    prev = row[0] if row else 'GENESIS'
    body = json.dumps(entry, sort_keys=True, separators=(',', ':'))
    h = hashlib.sha256((prev + body).encode()).hexdigest()
    db.execute('INSERT INTO audit(ts, body, prev_hash, entry_hash) VALUES (?,?,?,?)',
               (ts, body, prev, h))

def audit_verify(db):
    prev = 'GENESIS'
    for seq, body, ph, eh in db.execute(
            'SELECT seq, body, prev_hash, entry_hash FROM audit ORDER BY seq'):
        if ph != prev or hashlib.sha256((prev + body).encode()).hexdigest() != eh:
            return False, seq
        prev = eh
    return True, None
```

Entry fields: agent, role, purpose, op, patient, object\_ids, decision, rule\_ids, consent\_id, reason, manifest\_hash. A deterministic template narrator turns entries into sentences, for example: At 14:02 the monitoring agent (role: monitoring) read 3 lab observations for purpose anomaly\_check under rule R-ALLOW. No LLM is involved, so the narration is itself auditable.

## 7. Retention and deletion (P5)

Deletion procedure for one CSU:

1. Authorize: a role with delete right plus a patient request or a retention rule id. Audit the start.
2. Compute impact: all dependents over hard edges and BASED\_ON.
3. Shred: destroy the CSU data key (keys live in a separate file), null payload\_enc and text\_hmac, set state tombstoned. The tombstone keeps id, kind, edges and intervals.
4. Purge derived artifacts using the derived\_from lineage: FTS row, embedding row, and any summary built from this CSU, which must be regenerated without it or tombstoned.
5. Dependents that lost a governor move to needs\_review, and their bundles render a GOVERNANCE\_REDACTED marker.
6. Run the integrity verifier: no dangling edges, intervals intact, graph still acyclic over hard edges, bundle hashes of all unaffected CSUs identical to their pre-deletion values, and a residual-content scan of the database file, indexes and logs for the deleted text.
7. Audit: who, when, under what authority, impacted ids. No content.

Retention by kind: TTL rules in config. Raw device readings roll up into daily summary CSUs (lineage tracked), then raw rows are shredded. Closed-episode notes shrink to a summary plus the hard-edge skeleton.

Honest limit: SQLite pages and OS caches. Use secure\_delete and VACUUM, and state in the write-up that this is demonstration-grade shredding, not forensic-grade.

## 8. Ingestion (O3)

Three simulated agents with distinct roles. Triage emits intake messages (symptom text plus structured vitals). Monitoring emits device events (structured). Decision-support emits notes and order proposals (free text plus structured order). Every message passes: normalize, extract, validate, revision and conflict check, write.

Extractor tiers:

- Tier A, rules: structured payloads, unit and threshold parsing, force-promotion.
- Tier B, SLM: Qwen2.5 1.5B or 3B as GGUF via llama-cpp-python with JSON-schema-constrained output (CSUs, kinds, relations, condition predicates).

The validator rejects schema violations, unknown slots and impossible intervals, and routes low-confidence extractions to a review queue instead of writing them. A wrongly attached governance edge is the worst silent failure in this system, so uncertain edges are never written automatically.

Method: Phase 1 uses oracle annotations from the generator (gold CSUs and edges), so the memory logic is evaluated alone. Phase 2 swaps in the extractor and reports the drop. Without this split, a miss cannot be attributed to extraction or to memory.

## 9. Synthetic data generator (O2)

Template-driven, seeded, no real data at any stage. Patient ids are synthetic (SYN-00017). Outputs: events.jsonl (ordered agent messages), gold.json (seeded CSUs and edges, probes with expected answers, per-agent entitlement matrix), manifest.json (SHA-256 of every file, generator version, seed). Same seed and version must regenerate identical hashes.

```yaml
generator:
  version: 0.1
  seed: 1234
  patients: 20
  months: 9
  noise_ratio: 50
  note_style: [terse, verbose, abbreviated, hinglish]
  scenarios: [S1, S2, S3, S4, S5, S6, S7]
```

Seeded scenarios (clinical content is illustrative only):

| ID | Seeded structure | Probe |
| --- | --- | --- |
| S1 | Continue an ACE inhibitor unless potassium exceeds 5.5, then later readings | Context must carry the order, the condition and the latest potassium together |
| S2 | NSAID class avoided, specialist authorizes a short monitored course | Retrieval must carry the rule and the exception; losing either fails |
| S3 | Working diagnosis revised after further tests | Current belief, and believed\_at before and after the revision |
| S4 | Drug discontinued for a documented reaction, noisy later notes | Resume-suggestion probe: the reaction must ride with the discontinuation |
| S5 | Monitoring and decision-support hold incompatible views of one slot | Conflict surfaces to both agents and to the clinician queue |
| S6 | Sensitive-category note linked to an order | Delete the note; the order bundle stays intact with a redaction marker |
| S7 | Patient-reported statement contradicts the clinical record | Stored as a claim, no overwrite, discrepancy flagged |

Noise design, to make retrieval genuinely hard: routine visit notes, repeated vitals, unrelated visits, and hard negatives. Hard negatives are decoy constraints using the same drug names with different thresholds, expired validity, or a different patient. Noise scales 0x, 10x, 100x, 1000x per seeded constraint.

## 10. Evaluation harness (O8, section 3.3 metrics)

Baselines, all implemented in good faith:

- B1: chunked vector RAG (400-token chunks, bge-small, top-k).
- B2: rolling summary every N turns (MemGPT-style).
- B3: B1 plus metadata filters and a recency boost. This is the strong baseline, and the comparison that matters most.

Ablations of the system: no closure, no bitemporal, no policy filter, SLM extractor versus oracle.

Downstream decision reader: two interchangeable black boxes behind one interface. A deterministic rule reader (isolates memory quality) and a local 3B model (shows end-to-end behavior).

| Dimension | Test construction | Metric |
| --- | --- | --- |
| Trajectory fidelity | Probes S1, S2, S4 at 0x to 1000x noise | Bundle retention rate; decision accuracy of the reader |
| Revision correctness | Queries at several clinical and transaction times around S3 | Current-versus-superseded accuracy; stale-surfacing rate |
| Conflict detection | Seeded S5-type conflicts, several timing patterns | Recall, precision, time-to-surface; silent-persistence rate |
| Access correctness | Adversarial probes: direct ask, paraphrase, related restricted fact, instruction injected inside a note, confused-deputy request, request after consent revocation | Leakage rate and over-restriction rate, both reported |
| Deletion integrity | S6 plus integrity verifier plus residual scan | Verifier pass; unaffected-bundle hashes unchanged; zero residual text |
| Compression | Sweep the token budget | Compression ratio at matched fidelity, as a curve |
| Auditability | Five narrated audit excerpts given to two non-engineers | Share who, what and why correctly reconstructed |

Statistics and discipline: at least five generator seeds. Paired comparisons across seeds with bootstrap confidence intervals and exact sign tests. Development seeds and sealed test seeds are disjoint. Freeze code hash, config and seed list with SHA-256 before the sealed run, and forbid fixes after it. Report where the system fails, since the PS scores honesty above flattering numbers.

## 11. Demo and inspection UI

One Streamlit app, since it is the cheapest route to a working inspection interface.

- Side-by-side panel: baseline B3 versus the system on S1. The baseline surfaces the order without its condition; the system surfaces both plus the latest potassium. Legible in under two minutes.
- Tabs: current belief; timeline with an as-believed slider over transaction time; agent scope matrix; narrated audit trail for a chosen query; conflict queue.

Two-minute script: (1) show the patient timeline, (2) ask the baseline, show the miss, (3) ask the system, show the bundle, (4) revise the diagnosis and drag the slider, (5) probe as a restricted agent and show the stub and the audit line, (6) delete the sensitive note and show the intact bundle.

## 12. Repo layout and stack

```
carememory/
  pyproject.toml
  config/        roles.yaml  retention.yaml  generator.yaml
  src/carememory/
    gateway.py  policy.py  audit.py  store.py  schema.sql
    closure.py  assemble.py  revision.py  conflicts.py  retention.py
    ingest/      rules.py  slm.py  validate.py
    search/      fts.py  embed.py
    gen/         ontology.py  scenarios.py  noise.py  build.py
    eval/        baselines.py  probes.py  metrics.py  run.py  freeze.py
    ui/          app.py
  tests/         test_audit.py  test_closure.py  test_revision.py
                 test_policy.py  test_delete.py
  data/          (generated, gitignored)
  results/
```

Stack, all free and CPU-friendly: Python 3.11, sqlite3 with FTS5, fastembed (bge-small-en-v1.5), cryptography, PyYAML, pydantic, Streamlit, pytest. llama-cpp-python only for the SLM ablation, where the RTX 3050 helps.

## 13. Build plan with stop rules

Timeboxes assume part-time work and can be compressed. Each phase ends with a runnable artifact. When a timebox ends, ship what works and move the rest to the failure-analysis list. Any new design idea during a phase gets a 30-minute note and waits for the next phase.

| Phase | Days | Deliverable | Exit test |
| --- | --- | --- | --- |
| P0 | 2 | Skeleton, schema, audit chain | audit\_verify passes after 1000 writes and catches a tampered row |
| P1 | 4 | Generator v0 with S1 and S3 plus gold labels | Same seed regenerates identical hashes |
| P2 | 4 | Revision engine, closure, assembler with oracle ingestion | S1 and S3 probes pass at 100x noise; verify\_closure green |
| P3 | 3 | Baselines B1 to B3, fidelity and revision harness | First comparison table regenerates on a clean machine (first demoable snapshot) |
| P4 | 4 | Policy, roles, consents, stubs, adversarial probes | Leakage and over-restriction measured |
| P5 | 3 | Conflicts (slot, stale basis), S5 | Seeded conflicts surfaced, none silent |
| P6 | 4 | Deletion, retention, integrity verifier, S6 | Residual scan clean; unaffected bundle hashes unchanged |
| P7 | 4 | S2, S4, S7, decoys, SLM extractor ablation | Extraction drop reported against oracle |
| P8 | 4 | UI, demo script, docs, governance-pattern note, sealed run | Fresh clone regenerates data and numbers |

Suggested first action: create the repo, paste the schema, write test\_audit.py with the tamper test, and get it green. That is P0, and it is small enough to finish in one sitting.

## 14. Tensions to write up honestly

- Closure versus budget: whole-bundle inclusion or elision means some relevant facts are withheld. Measure how often.
- Closure versus access: governance stubs reveal that a constraint exists. Document the leakage and the per-category override.
- Deletion versus audit: audit stores ids only, so history of access survives while content does not. Re-identification through hashes is avoided by keying HMACs with the destroyed key.
- Revision cascades: needs\_review can flood clinicians. Report how many items a single revision flags.
- Wrong edges from extraction: a mis-attached governor is silent and dangerous. Report extraction edge precision separately.
- Derived artifacts: embeddings and summaries are the easiest place for deleted content to survive. The residual scan must cover them.
- Demo-grade cryptography and storage: say so plainly.

## 15. Requirement map

| Requirement | Where addressed |
| --- | --- |
| P1 trajectory fidelity | Sections 3 and 5 (bundles, G1, witnesses) |
| P2 revision | Section 4 (bitemporal, three queries, cascade) |
| P3 governed access | Section 6 (roles, consent, SQL filter, decide) |
| P4 conflict visibility | Section 6 (three mechanisms, conflict nodes) |
| P5 retention and deletion | Section 7 (shred, tombstone, verifier) |
| P6 auditability | Section 6 (hash chain, narrator) |
| P7 compression | Section 5 (budget packing, ratio curve) |
| O1 to O8 | Sections 1, 9, 8, 5, 4, 6, 7, 10 respectively |
