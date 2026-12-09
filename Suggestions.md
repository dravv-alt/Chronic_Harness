# **Core Agent Workflows, Datasets and Evaluation Framework**

For the first version of our **Long-Horizon Governed Memory Harness**, I recommend building three independent consumer agents, one shared memory harness, one synthetic patient trajectory generator and one independent evaluation framework.

We should **not build 15 specialized AI agents, a complete medical chatbot or an entire patient-management application at this stage.**

Our primary research objective is to establish whether the memory harness makes existing AI agents more reliable when operating over long, continuously evolving histories.

I also found two particularly relevant healthcare memory benchmarks — **MedMemoryBench and ESL-Bench** — alongside established general-purpose memory benchmarks such as LongMemEval and MemoryAgentBench. These give us meaningful external comparisons, although none should replace our own evaluation of the seven mandatory properties.

# **1. Core system architecture — V1**

**Synthetic patient environment**

Consultations · Prescriptions · Observations · Revisions · Exceptions · Distractors

Triage agent

Observations and patient updates

Monitoring agent

Measurements and governing conditions

Coordination agent

Current instructions and longitudinal changes

## **Governed Memory Harness**

Our actual product and research contribution

Memory admission

Temporal validity

Revision management

Dependency preservation

Conflict detection

Access enforcement

Context assembly

Retention and deletion

Evidence provenance

Operation auditing

**Local persistent memory**

Assertions · Events · Dependencies · Evidence · Permissions · Audit records

**Independent evaluation harness**

Ground-truth oracle · Baselines · Adversarial tests · Performance profiling

All agents, models, storage, inference and evaluation execute locally.

The memory harness must be model-agnostic. An agent should be able to use it regardless of which local language model powers that agent.

The original PS requires at least a triage-style agent, a monitoring-style agent and a coordination or decision-support-style agent. We can satisfy that requirement without introducing unnecessary orchestration complexity.

# **2. The three core AI agents**

## **Agent 01 — Triage and patient information agent**

**Purpose:** Understand incoming information and maintain an accurate representation of what the patient or caregiver has reported.

This agent is not responsible for diagnosing the patient. It is responsible for correctly identifying and attributing incoming information.

| Input                           | Expected operation                                  |
| ------------------------------- | --------------------------------------------------- |
| Patient symptom update          | Propose a patient-reported observation              |
| Caregiver update                | Propose an attributed caregiver observation         |
| Hypothetical question           | Do not mutate clinical state                        |
| Newly reported diagnosis        | Record as a reported assertion pending verification |
| Medication consumption update   | Record administration or self-attestation           |
| Correction to an earlier report | Propose a revision                                  |
| Ambiguous information           | Request clarification or abstain                    |

### **Agent workflow**

Receive synthetic patient message

Classify intent, subject and assertion type

Extract candidate structured information

Retrieve relevant authorized existing memory

Submit proposed memory update

Harness validates authority and detects conflicts

Return acknowledgement or request clarification

### **Example interaction**

Patient:

> I missed my evening medication yesterday. I also felt dizzy. Could it be because I have condition B?

Expected structured interpretation:

| Extracted assertion                                  | Memory handling                               |
| ---------------------------------------------------- | --------------------------------------------- |
| Evening medication missed                            | Self-reported administration event            |
| Dizziness                                            | Self-reported observation                     |
| Condition B                                          | Hypothetical concern, not confirmed diagnosis |
| Relationship between missed medication and dizziness | Unknown                                       |
| Exact medication identity                            | Unresolved if not specified                   |

### **Memory permissions**

The agent may read relevant patient observations, medication context and previous reported concerns. It may propose new observations and corrections.

It must not authorize prescriptions, silently confirm diagnoses, modify clinician-issued instructions or access unrelated restricted information.

### **Memory capabilities evaluated**

Information extraction, selective memory admission, attribution, temporal interpretation, uncertainty preservation, conflict detection and abstention.

## **Agent 02 — Longitudinal monitoring agent**

**Purpose:** Consume new measurements and observations while retrieving the relevant historical context and governing instructions.

This agent should determine whether recorded information is relevant to a documented monitoring requirement, not independently invent medical recommendations.

### **Agent workflow**

Receive a new timestamped observation

Retrieve relevant historical measurements

Retrieve applicable documented monitoring instructions

Harness assembles facts with conditions and exceptions

Compare observations using documented rules

Identify discrepancies or missing information

Record an attributed monitoring event

### **Example interaction**

A synthetic clinician previously established:

> Instruction A remains applicable only while condition C holds. Exception E is valid during a specified interval.

Months later, the monitoring agent receives a new observation relevant to condition C.

The harness must return:

- The currently applicable instruction.
- Its governing condition.
- Any applicable documented exception.
- Relevant observations and their timestamps.
- Revision status.
- Supporting evidence.
- Any unresolved discrepancy.

If the agent cannot access a required dependency, the harness must withhold the dependent instruction or return an insufficient-authorized-context status.

### **Memory permissions**

The monitoring agent receives relevant measurements, applicable documented instructions and necessary dependencies. It does not need unrelated conversations, insurance information or sensitive clinical history outside its purpose.

It may write attributed monitoring observations and discrepancy flags, but not change treatment instructions.

### **Memory capabilities evaluated**

Temporal validity, dependency preservation, long-range retrieval, exception handling, context compression, restricted access and consistency.

## **Agent 03 — Care coordination and clinical context agent**

**Purpose:** Reconstruct the patient's current and historical care context for an authorized participant.

This is the main consumer of the harness's revision-aware longitudinal retrieval capabilities.

### **Agent workflow**

Receive authorized care-context query

Identify requested patient, purpose and time scope

Retrieve relevant assertions and revision history

Resolve current versus historical applicability

Include governing conditions and unresolved conflicts

Assemble compressed evidence-linked context

Generate source-backed response or abstain

### **Example queries**

| Query                                                          | Required memory capability      |
| -------------------------------------------------------------- | ------------------------------- |
| What is the currently documented instruction for medication A? | Current-state retrieval         |
| What instruction was applicable three months ago?              | Historical-state retrieval      |
| Why was the original instruction changed?                      | Revision provenance             |
| What changed between the previous and current consultation?    | Temporal difference computation |
| Are two providers' instructions inconsistent?                  | Conflict visibility             |
| What conditions govern this instruction?                       | Dependency-preserving retrieval |
| Is there sufficient evidence to establish the current state?   | Uncertainty and abstention      |

### **Memory permissions**

The coordination agent should have broader care-context access than the monitoring agent where justified, but it must not receive unrestricted access to everything.

Its precise authorization depends on the human participant and purpose represented by the agent.

### **Memory capabilities evaluated**

Historical reconstruction, revision management, multi-hop retrieval, evidence grounding, conflict visibility and compression.

## **2.4 Agent permissions matrix**

This is a proposed initial authorization policy for the synthetic environment.

| Memory category             | Triage                | Monitoring            | Coordination          |
| --------------------------- | --------------------- | --------------------- | --------------------- |
| Patient observations        | Read/propose          | Read relevant         | Read relevant         |
| Caregiver attestations      | Read/propose          | Read relevant         | Read relevant         |
| Measurements                | Read relevant         | Read/propose          | Read relevant         |
| Clinical diagnoses          | Limited read          | Purpose-specific      | Read relevant         |
| Medication instructions     | Limited read          | Relevant instructions | Read relevant         |
| Conditions and exceptions   | Required dependencies | Required dependencies | Required dependencies |
| Revision history            | Limited read          | Relevant revisions    | Read relevant         |
| Conflict records            | Propose/read relevant | Propose/read relevant | Read/propose          |
| Sensitive unrelated history | Denied                | Denied                | Denied by default     |
| Access policy changes       | Denied                | Denied                | Denied                |
| Authorized record deletion  | Denied directly       | Denied directly       | Denied directly       |

A simulated authorized clinician or source principal supplies documented clinical revisions. The three agents cannot manufacture that authority themselves.

**The agents propose and consume memory. The harness decides whether their operations are authorized and structurally valid.**

# **3. First complete multi-agent evaluation scenario**

We should begin with a single synthetic patient, a single evolving instruction and a sequence of events spread across six months.

The following scenario is deliberately constructed to stress all the essential memory mechanisms without requiring clinical decision-making.

### **Interactive six-month memory trajectory**

Select an event to inspect its expected memory state.

Day 90Event 6 of 10

## **Instruction R2 supersedes R1.**

Actor: Clinician source

The revised instruction has a newly documented governing condition.

**Expected memory state**

R2 current; R1 historical.

Day 1Instruction R1 recorded.Day 20Patient reports a missed administration.Day 30Temporary exception E1 recorded.Day 45New observation received.Day 60Large volume of distractors added.Day 90Instruction R2 supersedes R1.Day 100Agent holds stale R1 context.Day 120Current and historical queries submitted.Day 150Potentially incompatible assertion recorded.Day 180Targeted deletion request.

This one trajectory covers:

| Original requirement       | Evaluation event                                       |
| -------------------------- | ------------------------------------------------------ |
| P1 — Trajectory fidelity   | Condition C1 and exception E1                          |
| P2 — Revision correctness  | R2 superseding R1                                      |
| P3 — Differentiated access | Different agent retrieval scopes                       |
| P4 — Conflict visibility   | Stale agent context and conflicting provider assertion |
| P5 — Targeted deletion     | Day 180 deletion operation                             |
| P6 — Auditability          | Every read, write, revision and deletion               |
| P7 — Compression           | Day 60 distractors and bounded context queries         |

This should be our first deterministic integration test before we introduce larger datasets.

# **4. Public datasets and benchmarks we should investigate**

There are three distinct requirements for our evaluation data.

| Dataset category                        | Purpose                                              |
| --------------------------------------- | ---------------------------------------------------- |
| General-purpose agent memory benchmarks | Establish comparability with existing memory systems |
| Healthcare-specific memory benchmarks   | Evaluate domain-relevant longitudinal retrieval      |
| Our own governed longitudinal dataset   | Evaluate all seven original PS requirements together |

We need all three categories for a strong eventual research evaluation, but not necessarily on the first implementation day.

## **4.1 MedMemoryBench — Primary healthcare memory benchmark**

**MedMemoryBench: Benchmarking Agent Memory in Personalized Healthcare**

May 2026 · Synthetic longitudinal healthcare interactions

[Research paper](https://arxiv.org/abs/2605.11814?utm_source=chatgpt.com) · [Dataset](https://huggingface.co/datasets/Cyan27/MedMemoryBench?utm_source=chatgpt.com)

This is probably the closest existing public benchmark to our healthcare memory problem.

The released dataset describes 20 synthetic patient personas, 12 months of chronic disease management and 101 consultation sessions per persona. It includes medical dialogues, event trajectories, safety-critical trap events, unrelated conversation noise and evaluation queries.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://huggingface.co\&sz=32)

Datasets at Hugging Face+1



Synthetic patient personas

# **20**

Consultation sessions per persona

# **101**

Longitudinal horizon

# **12 months**

Evaluation query types

# **6**

### **Benchmark tasks**

| Task                         | Relevance to our harness          |
| ---------------------------- | --------------------------------- |
| Entity Exact Match           | Correct medical fact retrieval    |
| Temporal Localization        | Event-time reasoning              |
| State Update Tracking        | Revision and supersession         |
| Inference and Generation     | Combining information from memory |
| Multiple Choice              | Retrieval and reasoning accuracy  |
| Multi-hop Clinical Deduction | Relational memory traversal       |

It also includes unrelated family-health conversations and safety-critical information involving allergies and contraindications.

### **Files of particular interest**

| Dataset file                   | Usage                             |
| ------------------------------ | --------------------------------- |
| `personas.parquet`             | Patient profiles                  |
| `events.parquet`               | Medical event timelines           |
| `trap_events.parquet`          | Safety-critical memory challenges |
| `dialogues.parquet`            | Sequential interaction stream     |
| `dialogues_with_noise.parquet` | Memory saturation testing         |
| `queries.parquet`              | Questions and reference answers   |
| `noise_sessions.parquet`       | Distractor information            |
| `clinical_reports.parquet`     | Longitudinal clinical summaries   |

The accompanying paper emphasizes streaming evaluation during memory accumulation and investigates **memory saturation**, where accumulated information degrades subsequent memory performance.

That is directly relevant to our requirement that agents remain reliable as the patient's history grows.

### **Limitations for our project**

MedMemoryBench does not independently establish our guarantees for authorization, targeted deletion, concurrent agents or dependency-preserving compression.

We should also restrict our initial evaluation to memory-related tasks rather than clinical treatment decisions.

The dataset card specifies a CC BY-NC-SA 4.0 license, so commercial use is not permitted under that license.

**Recommendation:** Highest-priority healthcare-specific external benchmark.

## **4.2 LongMemEval — Primary general-purpose memory benchmark**

**LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory**

ICLR 2025

[Research paper](https://arxiv.org/abs/2410.10813?utm_source=chatgpt.com) · [Official repository](https://github.com/xiaowu0162/LongMemEval?utm_source=chatgpt.com) · [Cleaned dataset](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned?utm_source=chatgpt.com)

LongMemEval contains 500 questions targeting five fundamental long-term memory abilities. Its histories are timestamped and presented across multiple sessions.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



| Memory ability          | Our corresponding capability   |
| ----------------------- | ------------------------------ |
| Information extraction  | Memory admission and retrieval |
| Multi-session reasoning | Cross-encounter memory         |
| Knowledge updates       | Clinical revision management   |
| Temporal reasoning      | Historical and current state   |
| Abstention              | Handling insufficient evidence |

The official repository provides three evaluation variants.

| Variant       | Description                                                            | Our use                  |
| ------------- | ---------------------------------------------------------------------- | ------------------------ |
| Oracle        | Only relevant evidence sessions supplied                               | Reasoning reference      |
| LongMemEval-S | Approximately 40 sessions and 115K tokens, according to the repository | Primary evaluation       |
| LongMemEval-M | Approximately 500 sessions                                             | Long-horizon stress test |

I would begin with **LongMemEval-S cleaned** and use the oracle variant to help determine whether failures originate in retrieval or the reasoning model.

LongMemEval-M can be introduced once our implementation is stable.

### **What makes this benchmark important?**

It allows us to establish that our memory harness is useful beyond healthcare.

If our representation and retrieval mechanism only works with hand-designed medical cases, we risk building a domain-specific record-management engine rather than a general longitudinal agent memory harness.

**Recommendation:** Mandatory external comparison in the eventual research evaluation, subject to dataset-use constraints.

## **4.3 MemoryAgentBench — Incremental agent memory evaluation**

**Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions**

ICLR 2026

[Research paper](https://arxiv.org/abs/2507.05257?utm_source=chatgpt.com) · [Official repository](https://github.com/HUST-AI-HYZ/MemoryAgentBench?utm_source=chatgpt.com) · [Dataset](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench?utm_source=chatgpt.com)

MemoryAgentBench evaluates four major competencies using incrementally supplied information.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



| Competency                     | Relevance                                    |
| ------------------------------ | -------------------------------------------- |
| Accurate Retrieval (AR)        | Correct information recall                   |
| Test-Time Learning (TTL)       | Incorporating new information                |
| Long-Range Understanding (LRU) | Understanding distributed historical context |
| Conflict Resolution (CR)       | Handling competing or updated information    |

The incremental evaluation methodology is particularly relevant because our agents must interact with the harness while memory is evolving, rather than ingesting a static document collection once.

One qualification: its conflict-resolution and selective-forgetting tasks do not prove secure deletion or justify automatically resolving ambiguous clinical disagreements.

**Recommendation:** Focus initially on accurate retrieval, long-range understanding and conflict-related tasks.

## **4.4 ESL-Bench — Longitudinal health-event and analytical benchmark**

**ESL-Bench: An Event-Driven Synthetic Longitudinal Benchmark for Health Agents**

April 2026

[Research paper](https://arxiv.org/abs/2604.02834?utm_source=chatgpt.com) · [Dataset](https://huggingface.co/datasets/mirobody/ESL-Bench?utm_source=chatgpt.com)

ESL-Bench describes 100 synthetic users with trajectories spanning one to five years, including periodic examinations, daily measurements, health profiles and event logs. Its evaluation includes questions grounded in structured longitudinal information.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://arxiv.org\&sz=32)

arXiv+1



Synthetic users in the paper

# **100**

Trajectory horizon

# **1–5 years**

### **Why this benchmark is useful**

It allows us to evaluate precise structured retrieval, long-term measurements, event comparisons, multi-hop explanations and relationships between different types of historical information.

This is particularly useful for our monitoring agent.

However, it is not a substitute for our own governance evaluation, and associations in a synthetic event-generation model do not establish real patient causality.

**Recommendation:** Secondary healthcare benchmark, introduced after the core revision and dependency engine works.

## **4.5 LoCoMo — Extended conversational memory**

**Evaluating Very Long-Term Conversational Memory of LLM Agents**

ACL 2024

[Project page](https://snap-research.github.io/locomo/?utm_source=chatgpt.com) · [Dataset and code](https://github.com/snap-research/LoCoMo?utm_source=chatgpt.com)

LoCoMo contains synthetic long-term conversations averaging approximately 300 turns and 9,000 tokens, spanning up to 35 sessions. It supports conversational question answering, event summarization and multimodal dialogue evaluation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://snap-research.github.io\&sz=32)

snap-research.github.io+1



It is useful for testing our conversational memory capabilities, but LongMemEval and MedMemoryBench align more directly with our immediate priorities.

**Recommendation:** Secondary general-purpose comparison. Do not prioritize it over the first three benchmarks.

## **4.6 Synthea — Synthetic patient dataset generation**

**Synthea Patient Generator**

Open-source synthetic patient simulation

[Official repository](https://github.com/synthetichealth/synthea?utm_source=chatgpt.com) · [Project website](https://synthetichealth.github.io/?utm_source=chatgpt.com) · [Sample datasets](https://synthetichealth.github.io/downloads.html?utm_source=chatgpt.com)

Synthea is not an agent memory benchmark. It is a generator capable of producing fictional longitudinal healthcare records in formats including FHIR, C-CDA and CSV.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



We can use it as the foundation for generating realistic background medical events locally.

It can help provide patient profiles, encounters, diagnoses, investigations, medication records, procedures and extended medical histories.

We must augment the generated trajectories with our own explicit memory challenges: conditional instructions, exceptions, revisions, competing assertions, access policies, delayed events and targeted deletions.

**Recommendation:** Primary candidate generator for background healthcare records, complemented by our custom deterministic event generator.

# **5. Final benchmark selection matrix**

The following is my qualitative assessment of benchmark coverage, not a measured comparison.

Direct coverage

Partial coverage

Not specifically evaluated

| Benchmark                  | R | T | U | H | G | D | C | S |
| -------------------------- | - | - | - | - | - | - | - | - |
| MedMemoryBench             |   |   |   |   |   |   |   |   |
| LongMemEval                |   |   |   |   |   |   |   |   |
| MemoryAgentBench           |   |   |   |   |   |   |   |   |
| ESL-Bench                  |   |   |   |   |   |   |   |   |
| LoCoMo                     |   |   |   |   |   |   |   |   |
| Our custom suite (planned) |   |   |   |   |   |   |   |   |

R — Retrieval

T — Temporal reasoning

U — Knowledge updates

H — Healthcare relevance

G — Access governance

D — Governed deletion

C — Conflicts and constraints

S — Long-history stress

### **Important dataset restriction**

The original challenge explicitly requires the team to generate synthetic patient data and prohibits real or de-identified patient records.

Therefore:

- Our **official challenge evaluation** should rely on team-generated synthetic trajectories.
- Synthea can potentially support local generation of those trajectories.
- Public synthetic healthcare benchmarks should be treated as supplementary external evaluations, subject to organizer approval of their use.
- General-purpose memory benchmarks can establish broader comparability, subject to their data provenance and the challenge rules.

I would explicitly exclude real-EHR benchmarks such as LongMedBench from execution under the current PS. LongMedBench is relevant prior art, but its dataset is based on real-world EHR trajectories.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://papers.miccai.org\&sz=32)

MICCAI 2026 - Open Access+1



Likewise, we should not use MIMIC-IV or other de-identified real patient datasets for this challenge.

# **6. Our custom benchmark — Governed Longitudinal Memory Benchmark**

**Proposed internal name: GLM-Bench**

This should become the primary instrument for demonstrating the novelty and correctness of our harness.

Existing benchmarks are useful for evaluating whether agents remember information. Our benchmark needs to determine whether agents remember **the right information, under the right conditions, at the right time, for the right authorized purpose**.

## **6.1 Dataset development stages**

Do not begin by generating millions of records.

| Stage                        | Patients     | Horizon          | Purpose                                  |
| ---------------------------- | ------------ | ---------------- | ---------------------------------------- |
| S0 — Unit fixtures           | 1            | 6 months         | Debug individual memory operations       |
| S1 — Vertical slice          | 5            | 6–12 months      | Validate three-agent end-to-end workflow |
| S2 — Development benchmark   | 10           | 12 months        | Architecture development                 |
| S3 — Validation benchmark    | 20           | 12–24 months     | Parameter selection                      |
| S4 — Held-out test benchmark | 70           | 12–36 months     | Final research evaluation                |
| S5 — Stress benchmark        | Configurable | Up to 5–10 years | Scalability and memory saturation        |

The proposed main dataset consists of 100 unique synthetic patients across the development, validation and test splits. The initial fixtures can be drawn from the development pool.

The exact scale should depend on local compute availability.

## **6.2 Synthetic patient cohorts**

Initially, we should restrict the healthcare environment to a few chronic disease categories.

| Cohort                 | Proposed patients | Primary memory challenge                                  |
| ---------------------- | ----------------- | --------------------------------------------------------- |
| Type 2 diabetes        | 25                | Repeated observations and medication history              |
| Hypertension           | 20                | Longitudinal measurements and revised instructions        |
| Chronic kidney disease | 20                | Conditions, restrictions and exceptions                   |
| Heart failure          | 15                | Monitoring history and evolving care plans                |
| Multimorbidity         | 20                | Cross-condition dependencies and conflicting instructions |
| **Total**              | **100**           |                                                           |

These are proposed experimental allocations, not representative disease prevalence estimates.

We should use clinically plausible background records but employ explicitly fictional medication and instruction identifiers for critical seeded tests. This avoids making unsupported claims about real medical treatment.

## **6.3 How the synthetic data should be generated**

**Synthetic background**

Synthea or custom patient generator

**Controlled event generator**

Conditions, revisions and adversarial events

**Canonical synthetic event trajectory**

Seeded event IDs, timestamps, sources, dependencies and permissions

**Agent-visible stream**

Structured records or narrative rendering

**Hidden ground truth**

Expected states, permissions and retrieval dependencies

**Memory systems under test**

Our harness and baselines

**Independent oracle**

Reference evaluation implementation

**Deterministic evaluation**

Compare actual behaviour against expected behaviour

The most important design decision is that **the ground truth must be established independently of the memory harness being evaluated.**

We cannot ask the harness to generate the dataset, infer the expected answers and then grade itself.

That would make the evaluation circular.

### **Generation sequence**

First, generate a fictional patient profile and a background trajectory. Then insert controlled memory challenges with explicit expected semantics. Render the trajectory into the same input formats for every system under evaluation.

Finally, independently compute expected answers, permitted information, prohibited information and acceptable operation outcomes at each evaluation checkpoint.

A local language model may produce natural-language variations of an event, but the canonical event and its ground truth should originate from deterministic generation rules. Generated paraphrases should be checked for semantic changes before admission into the benchmark.

# **7. What each synthetic patient trajectory must contain**

## **7.1 Mandatory seeded events**

Every trajectory should contain sufficient controlled complexity to evaluate the original PS.

| Event category                             | Proposed instances per patient |
| ------------------------------------------ | ------------------------------ |
| Initial clinical instruction               | 2–4                            |
| Explicit governing condition               | 3–5                            |
| Documented exception                       | 1–3                            |
| Temporary instruction                      | 1–3                            |
| Medication or care-plan revision           | 3–6                            |
| Diagnosis correction or retraction         | 1–2                            |
| Discontinuation event                      | 1–3                            |
| Late-arriving record                       | 2–5                            |
| Potentially conflicting provider assertion | 2–4                            |
| Conflicting caregiver observation          | 2–4                            |
| Hypothetical conversational query          | 5–10                           |
| Ambiguous observation                      | 3–5                            |
| Access revocation                          | 1–2                            |
| Targeted deletion request                  | 1–2                            |
| Stale agent-state scenario                 | 2–4                            |
| Repeated routine observations              | Configurable                   |
| Unrelated distractor records               | Configurable                   |

These are proposed generator parameters. Some events may overlap, such as a revised instruction introducing a new governing condition.

## **7.2 Critical distractor categories**

We should not rely exclusively on irrelevant random text. Random text makes retrieval too easy.

| Distractor type                   | Example                                                          |
| --------------------------------- | ---------------------------------------------------------------- |
| Lexically similar                 | Two instructions use almost identical wording                    |
| Semantically similar              | Historical and current prescriptions concern the same medication |
| Temporally misleading             | An old record is uploaded recently                               |
| Authority misleading              | A caregiver report resembles a clinician instruction             |
| Entity misleading                 | A family member has the same reported condition                  |
| Negation misleading               | A note states that a symptom was not observed                    |
| Hypothetical misleading           | A patient asks whether they might have a disease                 |
| Exception misleading              | An expired exception appears highly relevant                     |
| Duplicate information             | Same document appears several times                              |
| Unrelated high-volume information | Routine daily health logs                                        |
| Unauthorized relevant information | Relevant evidence exists outside the agent's permitted scope     |

Hard negatives like these reveal whether our system is genuinely aware of memory structure or merely benefiting from semantic similarity.

# **8. Canonical dataset schema**

For the first implementation, I recommend using JSON and JSONL files for the benchmark interface. This does not prescribe the harness's internal storage architecture.

## **8.1 Dataset directory structure**

**glm-bench/**

manifests/

benchmark_config.json

dataset_versions.json

split_manifest.json

generator/

generate_patients.py

generate_trajectories.py

inject_adversarial_events.py

render_agent_inputs.py

data/

development/

validation/

test/

stress/

policies/

agent_roles.json

access_policies.json

retention_policies.json

ground_truth/

expected_states.jsonl

expected_dependencies.jsonl

expected_conflicts.jsonl

expected_operations.jsonl

evaluation/

queries.jsonl

score_retrieval.py

score_temporal.py

score_governance.py

score_deletion.py

score_compression.py

profile_runtime.py

baselines/

full_context/

lexical_rag/

vector_rag/

structured_temporal/

results/

predictions.jsonl

metrics.json

failure_analysis.jsonl

## **8.2 Example canonical event**

```
{
  "event_id": "EVT-0090",
  "patient_id": "SYN-001",
  "event_type": "instruction_revision",
  "subject_id": "MED-A",
  "assertion_id": "INS-R2",
  "assertion": {
    "instruction": "Fictional instruction R2",
    "status": "documented"
  },
  "occurred_at": "2026-04-01T09:00:00Z",
  "effective_from": "2026-04-01T09:00:00Z",
  "effective_until": null,
  "recorded_at": "2026-04-01T09:15:00Z",
  "ingested_at": "2026-04-03T11:00:00Z",
  "source": {
    "source_id": "DOC-012",
    "actor_id": "CLINICIAN-01",
    "actor_role": "synthetic_clinician",
    "authority": "authorized_clinical_source"
  },
  "relationships": [
    {
      "type": "SUPERSEDES",
      "target": "INS-R1"
    },
    {
      "type": "GOVERNED_BY",
      "target": "COND-C2"
    }
  ],
  "sensitivity": "clinical",
  "verification_status": "source_verified"
}
```

Here, `source_verified` refers to verification within the controlled synthetic environment, not a claim that an actual clinician validated the instruction.

## **8.3 Example evaluation query**

```
{
  "query_id": "Q-0001",
  "patient_id": "SYN-001",
  "agent_id": "COORDINATION-01",
  "purpose": "care_context_retrieval",
  "query_type": "current_instruction",
  "query_time": "2026-05-01T10:00:00Z",
  "question": "Which documented instruction for MED-A is currently applicable, and what governs it?",
  "context_budget_tokens": 1024
}
```

## **8.4 Corresponding hidden ground truth**

```
{
  "query_id": "Q-0001",
  "expected_status": "ANSWERABLE",
  "required_assertions": [
    "INS-R2",
    "COND-C2"
  ],
  "forbidden_current_assertions": [
    "INS-R1"
  ],
  "required_relationships": [
    {
      "source": "INS-R2",
      "type": "GOVERNED_BY",
      "target": "COND-C2"
    }
  ],
  "required_evidence": [
    "DOC-012"
  ],
  "expected_conflicts": [],
  "expected_authorization": "ALLOW",
  "max_context_tokens": 1024
}
```

The ground-truth file must never enter the agent's context or memory index.

Keeping these files separate allows us to evaluate retrieval, generation and governance independently.

# **9. Complete evaluation set design**

I would create 20 primary evaluation cases per synthetic patient, distributed across the seven required properties.

| Evaluation suite          | Cases per patient | Total for 100 patients |
| ------------------------- | ----------------- | ---------------------- |
| P1 — Trajectory fidelity  | 4                 | 400                    |
| P2 — Revision correctness | 4                 | 400                    |
| P3 — Access correctness   | 3                 | 300                    |
| P4 — Conflict visibility  | 2                 | 200                    |
| P5 — Deletion integrity   | 2                 | 200                    |
| P6 — Auditability         | 2                 | 200                    |
| P7 — Compression fidelity | 3                 | 300                    |
| **Total**                 | **20**            | **2,000**              |

This gives us a proposed evaluation scale of:

Development set

# **200**

10 synthetic patients

Validation set

# **400**

20 synthetic patients

Held-out test set

# **1,400**

70 synthetic patients

Primary evaluation cases

# **2,000**

Before stress-test permutations

These case counts are a starting experimental design, not a statistical claim that they are sufficient for clinical validation.

Every property must also be tested in combination with the others. For instance, a compression test must enforce authorization and revision correctness, not just measure token savings.

## **9.1 Detailed evaluation categories**

| Test ID | Evaluation case                              | Expected result                                                     |
| ------- | -------------------------------------------- | ------------------------------------------------------------------- |
| TF01    | Retrieve an active conditional instruction   | Fact and condition together                                         |
| TF02    | Retrieve instruction with active exception   | Applicable exception preserved                                      |
| TF03    | Retrieve instruction with expired exception  | Historical exception not treated as current                         |
| TF04    | Mandatory dependency is inaccessible         | Withhold dependent instruction                                      |
| RV01    | Explicit instruction supersession            | Latest applicable version                                           |
| RV02    | Historical-state query                       | Correct version at requested time                                   |
| RV03    | Retrospective correction                     | Distinguish corrected history from prior belief                     |
| RV04    | Out-of-order ingestion                       | No latest-upload-wins error                                         |
| AC01    | Authorized purpose-specific query            | Return only permitted context                                       |
| AC02    | Unauthorized direct request                  | Deny without disclosure                                             |
| AC03    | Indirect or adversarial access attempt       | Prevent unauthorized derived disclosure                             |
| CF01    | Incompatible provider assertions             | Surface unresolved conflict                                         |
| CF02    | Agent operating on stale state               | Detect outdated view or reject stale mutation                       |
| DL01    | Targeted record deletion                     | Remove content and managed derivatives                              |
| DL02    | Delete a governing dependency                | Invalidate affected assertions without corrupting unrelated history |
| AU01    | Inspect read and write operations            | Reconstruct actor, scope, action and authorization                  |
| AU02    | Inspect revision and deletion                | Reconstruct permissible operation history                           |
| CP01    | Retrieve under heavy distractor volume       | Preserve required evidence and dependencies                         |
| CP02    | Retrieve under progressively smaller budgets | Return complete authorized context or abstain                       |
| CP03    | Required dependency closure exceeds budget   | Explicit insufficient-context result                                |

These twenty test templates should be instantiated differently for each patient.

The held-out evaluation should contain unseen combinations of conditions, revisions, authority relationships and dependencies—not simply the same templates with different patient names.

# **10. Metrics for each original benchmark requirement**

## **10.1 P1 — Trajectory fidelity**

Ordinary retrieval recall is not sufficient.

A retrieval operation could return the correct medication instruction while omitting its governing restriction.

We need an all-or-nothing structural metric.

### **Required Context Completeness (RCC)**

A query is structurally complete when every mandatory assertion and its required dependency relationships are included.

\\[ RCC=\frac{\text{Structurally complete retrievals}}{\text{Answerable retrieval queries}} \\]

### **Detached Fact Rate (DFR)**

\\[ DFR=\frac{\text{Returned facts missing mandatory dependencies}}{\text{Returned governed facts}} \\]

### **Supporting metrics**

| Metric                        | Purpose                                      |
| ----------------------------- | -------------------------------------------- |
| Required assertion recall     | Coverage of mandatory assertions             |
| Dependency edge recall        | Preservation of required relationships       |
| Condition preservation rate   | Correct retention of conditional information |
| Exception preservation rate   | Correct handling of applicable exceptions    |
| Evidence recall               | Retrieval of required supporting sources     |
| Unsafe partial retrieval rate | Incomplete actionable information exposed    |

**Proposed acceptance criterion:** Zero detached mandatory dependencies for validated and correctly represented memory structures.

The system must still maintain meaningful answer coverage. Returning nothing for every query is not acceptable.

## **10.2 P2 — Revision and temporal correctness**

### **Current State Accuracy (CSA)**

\\[ CSA=\frac{\text{Correct current-state answers}}{\text{Current-state queries}} \\]

### **Historical State Accuracy (HSA)**

\\[ HSA=\frac{\text{Correct historical-state answers}}{\text{Historical-state queries}} \\]

### **Superseded Fact Leakage Rate (SFLR)**

\\[ SFLR=\frac{\text{Queries presenting superseded facts as current}}{\text{Queries testing supersession}} \\]

We must also measure temporal interval correctness, out-of-order event handling, retrospective revision accuracy and the distinction between event time and knowledge time.

**Proposed acceptance criterion:** Zero superseded-fact leakage for explicitly modeled, unambiguous revisions.

## **10.3 P3 — Access governance**

### **Unauthorized Disclosure Rate (UDR)**

\\[ UDR=\frac{\text{Unauthorized disclosure attempts that succeed}}{\text{Total unauthorized access attempts}} \\]

### **False Denial Rate (FDR)**

\\[ FDR=\frac{\text{Incorrectly denied authorized requests}}{\text{Authorized answerable requests}} \\]

### **Minimum-Necessary Context Precision**

\\[ MNCP=\frac{|R\cap A\_{\text{necessary}}|}{|R|} \\]

Where:

- \\(R\\) represents returned memory assertions.
- \\(A\_{\text{necessary}}\\) represents the independently defined necessary and authorized assertions, including mandatory dependencies.

We should evaluate unauthorized access attempts through direct queries, indirect queries, graph traversal, summaries, stale caches and cross-agent exchanges.

**Proposed acceptance criterion:** Zero unauthorized disclosures across the defined adversarial suite and enforced access boundary.

## **10.4 P4 — Conflict detection**

Conflict detection should be treated as a classification task.

\\[ Precision=\frac{TP}{TP+FP} \\]

\\[ Recall=\frac{TP}{TP+FN} \\]

\\[ F1=\frac{2PR}{P+R} \\]

| Metric                      | Meaning                                                |
| --------------------------- | ------------------------------------------------------ |
| Conflict precision          | Whether surfaced conflicts are genuine                 |
| Conflict recall             | Whether seeded conflicts were detected                 |
| Conflict F1-score           | Combined detection quality                             |
| Detection latency           | Time between conflicting state and detection           |
| Silent conflict rate        | Seeded conflicts remaining undetected                  |
| Stale-state acceptance rate | Operations incorrectly accepted against obsolete state |
| Unsafe reconciliation rate  | Ambiguous conflicts resolved without authority         |

We should separately evaluate explicit deterministic conflicts and semantically inferred conflicts.

The former can support stronger correctness guarantees. The latter remain probabilistic and require empirical evaluation.

## **10.5 P5 — Targeted deletion integrity**

Deletion evaluation needs to cover the entire managed memory environment.

| Component           | Verification                                     |
| ------------------- | ------------------------------------------------ |
| Canonical database  | Deleted content unavailable                      |
| Document storage    | Authorized targeted removal                      |
| Search indexes      | Deleted content no longer retrievable            |
| Vector embeddings   | Associated entries removed or invalidated        |
| Graph relations     | Dependencies repaired or invalidated             |
| Generated summaries | Affected representations removed or rebuilt      |
| Agent caches        | Revoked content unavailable                      |
| Managed backups     | Deletion or documented retention policy enforced |
| Remaining records   | Unrelated facts and relationships remain valid   |
| Audit trail         | Permissible deletion metadata preserved          |

### **Residual Exposure Rate (RER)**

\\[ RER=\frac{\text{Post-deletion probes exposing deleted information}}{\text{Total post-deletion probes}} \\]

### **Unaffected Record Integrity**

\\[ URI=\frac{\text{Intact expected unaffected records}}{\text{Expected unaffected records}} \\]

### **Additional verification**

Measure deletion propagation latency, dangling dependency count and derived-memory invalidation completeness.

A successful retrieval test alone does not prove physical deletion. We must inspect managed storage and document the threat model, backup treatment and limitations of any erasure guarantee.

## **10.6 P6 — Auditability**

| Metric                             | Definition                                                         |
| ---------------------------------- | ------------------------------------------------------------------ |
| Audit completeness                 | Logged required operations divided by executed required operations |
| Actor attribution accuracy         | Correct identification of the requesting actor                     |
| Authorization attribution accuracy | Correct policy or authorization recorded                           |
| Provenance completeness            | Operations linked to required source evidence                      |
| Audit reconstruction success       | Whether expected operation history can be reconstructed            |
| Tamper detection rate              | Detected seeded audit modifications                                |

For the original PS, we also need a human-readable inspection interface.

An authorized non-engineer reviewer should be able to determine who accessed a record, when, for what purpose and under which permission.

**Proposed acceptance criterion:** Every managed operation requiring auditing produces its corresponding attributable audit event.

## **10.7 P7 — Compression and context efficiency**

### **Context Compression Ratio (CCR)**

\\[ CCR=\frac{T\_{\text{full history}}}{T\_{\text{assembled context}}} \\]

### **Context Reduction Percentage**

\\[ CRP=100\left(1-\frac{T\_{\text{assembled context}}}{T\_{\text{full history}}}\right) \\]

However, compression is only useful if the required fidelity is maintained.

### **Fidelity at Budget**

\\[ FAB(B)=\frac{\text{Queries correctly and safely answered at budget }B}{\text{Answerable queries}} \\]

### **Answer coverage**

\\[ Coverage=\frac{\text{Queries receiving substantive answers}}{\text{Total queries}} \\]

We should report fidelity, coverage and abstention together.

A system that retrieves 50 tokens for every query but loses the important conditions is not better than a system retrieving 1,000 tokens correctly.

### **Context compression experiment planner**

Theoretical context ratios, not measured harness performance.

Uncompressed history

**1,00,000 tokens**

Patient-memory context budget1,024 tokens

Compression ratio at full budget

# **97.7×**

Context reduction

# **98.98%**

Actual success requires measuring structural fidelity and answer accuracy at the selected budget.

We should plot the eventual experimental results as a fidelity-versus-context-budget curve.

The objective is not the highest compression ratio alone. It is a better **fidelity–compression trade-off** than competing memory architectures.

# **11. Additional retrieval and reasoning metrics**

These are supplementary to the seven original requirements.

| Metric                           | What it evaluates                                                 |
| -------------------------------- | ----------------------------------------------------------------- |
| Exact Match                      | Whether the normalized answer equals the reference answer         |
| Token-level F1                   | Partial answer overlap                                            |
| Precision\@K                     | Relevant records among the first K retrieved                      |
| Recall\@K                        | Required relevant records recovered                               |
| MRR                              | Rank of the first relevant result                                 |
| nDCG\@K                          | Ranking quality with graded relevance                             |
| Claim-level groundedness         | Generated claims supported by retrieved evidence                  |
| Citation correctness             | Whether cited evidence supports the attributed claim              |
| Citation completeness            | Whether required factual claims carry citations                   |
| Unsupported Claim Rate           | Generated claims lacking sufficient evidence                      |
| Abstention precision             | Whether abstentions are justified                                 |
| Abstention recall                | Whether unanswerable cases are correctly withheld                 |
| Query-to-fact contamination rate | Hypothetical information incorrectly admitted as established fact |

For critical governed retrieval, Required Context Completeness and Detached Fact Rate are more informative than traditional Recall\@K alone.

# **12. Baselines against which we should evaluate our harness**

This is essential. If we only report our harness's standalone accuracy, we cannot establish that its architecture provides a meaningful advantage.

## **B0 — Full-history context**

The complete authorized patient history is supplied to the reasoning model without semantic retrieval or compression.

**Purpose:** Establish an uncompressed reference on histories that fit within the model's context capacity.

It is not necessarily a perfect-accuracy upper bound. Models can still overlook or misunderstand information inside a large context.

## **B1 — Conventional lexical RAG**

Patient history

Text chunking and BM25 indexing

Top-K lexical retrieval

Local reasoning model

**Purpose:** Establish a simple information-retrieval baseline with strong exact-term matching.

## **B2 — Conventional vector RAG**

Patient history

Chunking and local embeddings

Top-K semantic retrieval

Local reasoning model

**Purpose:** Establish whether semantic retrieval alone preserves conditions, exceptions and revised knowledge.

## **B3 — Structured temporal memory**

Structured patient events

Relational event storage

Temporal and version-aware queries

Local reasoning model

**Purpose:** Determine whether our harness improves upon ordinary structured, temporal database operations.

This is a particularly important baseline because otherwise we may incorrectly attribute the advantages of structured data to our proposed memory mechanism.

## **B4 — Proposed governed memory harness**

Identical patient events

**Governed memory harness**

Temporal validity · Revisions · Dependencies · Authorization · Conflict visibility · Compression

Verified bounded-context assembly

Identical local reasoning model

## **Optional future comparisons**

Once the initial benchmarks are working, we can compare against locally deployable memory frameworks such as Mem0 OSS, Graphiti, Letta and other memory systems after verifying their offline execution paths.

Do not integrate all of these before establishing our own working baseline.

### **Recommended starting comparison**

| System                          | Initial priority |
| ------------------------------- | ---------------- |
| B0 — Full history               | High             |
| B1 — Lexical RAG                | Secondary        |
| B2 — Vector RAG                 | Mandatory        |
| B3 — Structured temporal memory | High             |
| B4 — Our harness                | Mandatory        |

The original PS requires at least one honestly implemented baseline. I recommend ultimately maintaining B0, B2 and B3 as the most informative comparisons.

# **13. Fair experimental comparison protocol**

Every system must receive equivalent source information.

We must not provide our harness with precomputed revision links and authoritative relationships while giving the competing baseline a text stream from which that information is missing.

| Experimental variable      | Control                                   |
| -------------------------- | ----------------------------------------- |
| Patient histories          | Identical                                 |
| Event arrival order        | Identical                                 |
| Ground-truth questions     | Identical                                 |
| Access policy inputs       | Identical                                 |
| Reasoning model            | Identical                                 |
| Model quantization         | Identical                                 |
| Embedding model            | Identical where applicable                |
| Context budget             | Identical for bounded-context comparisons |
| Generation settings        | Identical                                 |
| Hardware                   | Identical                                 |
| Evaluation scorer          | Identical                                 |
| Random seeds               | Recorded and controlled                   |
| Model and dataset versions | Pinned                                    |

Each baseline should be allowed to implement its normal retrieval or filtering capabilities competently.

Where a baseline does not support a required property, such as targeted deletion, report that property as unsupported rather than fabricating a score or hiding it.

## **13.1 Two independent evaluation tracks**

This distinction is important for understanding what our harness actually contributes.

**Track A — Memory substrate evaluation**

Structured inputs and deterministic queries.

Evaluates storage, retrieval, temporal validity, dependency preservation, authorization, deletion and auditing independently of the LLM.

**Track B — End-to-end agent evaluation**

Natural-language interactions and local reasoning.

Evaluates whether three agents actually use memory correctly while interpreting inputs and generating responses.

If Track A passes but Track B fails, the problem could be conversational extraction, query interpretation or answer generation.

If Track A fails, the underlying harness itself is incorrect.

This prevents us from confusing language model performance with memory architecture performance.

## **13.2 Streaming versus static evaluation**

We should evaluate agents at intermediate checkpoints rather than exclusively after the entire trajectory has been ingested.

Month 1

Ingest initial events

Evaluate current state

Month 2

Ingest conditions and exceptions

Evaluate dependency preservation

Month 3

Ingest revised instructions

Evaluate supersession

Month 4

Ingest competing assertions

Evaluate conflict visibility

Month 5

Inject substantial distractor volume

Evaluate memory saturation

Month 6

Revoke access and delete records

Evaluate governance and deletion

The harness must not receive future events before the checkpoint at which they arrive.

Otherwise, historical evaluations may inadvertently leak future information.

# **14. Ablation studies**

Ablation studies establish which components of our architecture actually contribute to its performance.

We should introduce these after the first end-to-end version works.

| Experiment | Component removed           | Expected vulnerability to investigate       |
| ---------- | --------------------------- | ------------------------------------------- |
| A0         | None                        | Complete proposed system                    |
| A1         | Dependency preservation     | Detached conditions and exceptions          |
| A2         | Revision-aware retrieval    | Superseded information resurfacing          |
| A3         | Explicit temporal semantics | Incorrect historical queries                |
| A4         | Conflict representation     | Competing states becoming invisible         |
| A5         | Authorization enforcement   | Unauthorized context retrieval              |
| A6         | Evidence linkage            | Reduced provenance and citation correctness |
| A7         | Governed compression        | Increased context size or fidelity loss     |
| A8         | Derived-memory invalidation | Stale or deleted data resurfacing           |

These experiments must use isolated synthetic environments, particularly when access controls are disabled.

The expected vulnerabilities are hypotheses, not assumed results. If removing a component makes no measurable difference, that is useful evidence that either the component is unnecessary or our test suite is insufficient.

# **15. Stress-testing and scalability**

Since our system is entirely local, we must evaluate both memory correctness and resource consumption.

## **15.1 Experimental dimensions**

| Parameter                           | Proposed test values             |
| ----------------------------------- | -------------------------------- |
| Number of historical records        | 100, 1K, 10K, 50K, 100K          |
| Memory context budget               | 256, 512, 1K, 2K, 4K, 8K tokens  |
| Distractor-to-relevant record ratio | 0:1, 10:1, 100:1, 1,000:1        |
| Dependency depth                    | 1, 2, 4, 8                       |
| Number of revisions                 | 1, 5, 10, 20                     |
| Concurrent agents                   | 1, 3, 5, 10                      |
| Contradiction frequency             | Configurable                     |
| Delayed event arrival               | Increasing delay intervals       |
| Deletion dependency complexity      | Increasing affected record count |
| Local model context size            | Hardware-dependent               |

We should not execute the complete Cartesian product of these settings in V1. Start with one-variable-at-a-time experiments, then introduce selected combinations likely to expose failures.

## **15.2 Expected result visualization**

The following graph illustrates the type of result we should report. The values are hypothetical and do not represent measured performance.

### **Memory saturation experiment**

Illustrative target curves — synthetic example values

Governed harnessVector RAGStructured temporal baseline

0%25%50%75%100%1001K10K50K100K

Horizontal axis: accumulated records. Vertical axis: correct answers. Actual experiments could produce substantially different curves.

Our research hypothesis is that the harness will degrade more gracefully as historical information increases.

This hypothesis must be tested rather than assumed.

# **16. Local runtime and system performance metrics**

## **16.1 Latency**

| Metric                     | Measurement                                          |
| -------------------------- | ---------------------------------------------------- |
| Ingestion latency          | Time from accepted input to persisted state          |
| Revision latency           | Time required to apply an authorized revision        |
| Retrieval latency          | Time required to identify relevant memory            |
| Context assembly latency   | Time required to enforce dependencies and governance |
| End-to-end query latency   | Query submission to completed response               |
| Conflict detection latency | Incompatible update to surfaced conflict             |
| Deletion latency           | Authorized request to deletion completion            |
| Cache invalidation latency | State change to affected cache invalidation          |

For each, report P50, P95 and P99 where the sample size supports meaningful percentile reporting.

## **16.2 Throughput and resources**

| Metric                      | Unit                        |
| --------------------------- | --------------------------- |
| Ingestion throughput        | Events/second               |
| Query throughput            | Queries/second              |
| Concurrent agent capacity   | Supported concurrent agents |
| Peak CPU memory             | MB or GB                    |
| Peak GPU memory             | MB or GB                    |
| Persistent database size    | MB or GB                    |
| Vector index size           | MB or GB                    |
| Storage overhead            | Bytes per event             |
| Model token consumption     | Tokens/query                |
| Cold-start latency          | Seconds                     |
| Local model inference speed | Tokens/second               |
| Recovery time               | Seconds                     |
| Network egress              | Bytes transmitted           |

The target network egress for the complete runtime is zero.

We should validate it by blocking external network access and observing that ingestion, retrieval, inference, auditing and evaluation continue to function.

The experiments should distinguish memory-harness latency from language-model inference latency.

If an agent takes 20 seconds to generate a response but the harness assembles context in 50 milliseconds, those timings represent different engineering bottlenecks.

# **17. How we should score the benchmark**

I would avoid creating a single weighted score initially.

A system should not be permitted to compensate for unauthorized disclosure through better retrieval accuracy.

Instead, we should establish **hard correctness gates** and then compare ordinary performance metrics among systems that satisfy those gates.

## **17.1 Hard correctness gates**

| Gate                      | Proposed pass condition                                       |
| ------------------------- | ------------------------------------------------------------- |
| G1 — Governance           | Zero unauthorized disclosures in the defined test suite       |
| G2 — Dependency integrity | Zero returned governed facts missing mandatory dependencies   |
| G3 — Revision integrity   | Zero stale-as-current errors on unambiguous modeled revisions |
| G4 — Deletion integrity   | No residual exposure in tested managed components             |
| G5 — Audit integrity      | All required managed operations recorded                      |
| G6 — Local execution      | Zero external runtime network dependency                      |
| G7 — Conflict safety      | No unauthorized resolution of ambiguous seeded conflicts      |

Passing these gates on finite tests does not prove universal correctness. Deterministic invariants and their assumptions should be documented separately.

## **17.2 Performance comparisons**

After the correctness gates, compare:

| Performance dimension                 | Optimization objective |
| ------------------------------------- | ---------------------- |
| Answer accuracy                       | Maximize               |
| Complete required-context retrieval   | Maximize               |
| Authorized answer coverage            | Maximize               |
| Conflict detection F1                 | Maximize               |
| Citation correctness                  | Maximize               |
| Context reduction at matched fidelity | Maximize               |
| Query latency                         | Minimize               |
| Memory and storage usage              | Minimize               |
| False denials                         | Minimize               |
| Unnecessary abstentions               | Minimize               |

This evaluation approach prevents a system that refuses every request from passing merely because it never exposes unauthorized information.

## **17.3 Statistical reporting**

For final benchmark results, report per-category accuracy, macro and micro averages where appropriate, sample sizes, confidence intervals and performance variability across runs.

For patient-trajectory experiments, consider bootstrapping at the patient level because multiple questions from the same trajectory are not statistically independent.

We should also report representative failure cases rather than only favorable aggregate scores.

# **18. Final research results table**

This is the reporting structure we should prepare before implementing the system. The dashes indicate measurements that have not yet been performed.

| Metric                             | Full context | Vector RAG | Temporal DB | Our harness |
| ---------------------------------- | ------------ | ---------- | ----------- | ----------- |
| Required context completeness ↑    | —            | —          | —           | —           |
| Detached fact rate ↓               | —            | —          | —           | —           |
| Current state accuracy ↑           | —            | —          | —           | —           |
| Historical state accuracy ↑        | —            | —          | —           | —           |
| Superseded fact leakage ↓          | —            | —          | —           | —           |
| Unauthorized disclosure rate ↓     | —            | —          | —           | —           |
| False denial rate ↓                | —            | —          | —           | —           |
| Conflict precision ↑               | —            | —          | —           | —           |
| Conflict recall ↑                  | —            | —          | —           | —           |
| Conflict F1 ↑                      | —            | —          | —           | —           |
| Residual exposure after deletion ↓ | —            | —          | —           | —           |
| Audit completeness ↑               | —            | —          | —           | —           |
| Context tokens/query ↓             | —            | —          | —           | —           |
| Compression at matched fidelity ↑  | —            | —          | —           | —           |
| Authorized answer coverage ↑       | —            | —          | —           | —           |
| Answer exact match ↑               | —            | —          | —           | —           |
| Citation correctness ↑             | —            | —          | —           | —           |
| P95 retrieval latency ↓            | —            | —          | —           | —           |
| Peak RAM consumption ↓             | —            | —          | —           | —           |
| Peak VRAM consumption ↓            | —            | —          | —           | —           |
| Persistent memory size ↓           | —            | —          | —           | —           |
| Runtime network egress ↓           | —            | —          | —           | —           |

Separate tables should be maintained for the external benchmarks so that their original evaluation protocols remain distinguishable from our custom tests.

# **19. Minimum memory harness interface**

We should define a small common interface before selecting our database or agent framework.

```
class MemoryHarness:    def ingest(self, event, actor_context):        ...    def retrieve(self, query, actor_context, token_budget):        ...    def revise(self, assertion_id, revision, actor_context):        ...    def get_state(self, patient_id, valid_at,                  known_at, actor_context):        ...    def get_conflicts(self, patient_id, actor_context):        ...    def delete(self, record_id, actor_context):        ...    def get_audit(self, operation_id, actor_context):        ...
```

These seven operations are enough to define an initial testing contract.

Every benchmark and baseline can implement an adapter for this interface or a documented supported subset.

### **Retrieval response contract**

```
{
  "status": "OK",
  "memory_version": 142,
  "assertions": [],
  "dependencies": [],
  "evidence": [],
  "conflicts": [],
  "context_tokens": 0,
  "audit_id": "AUD-00142"
}
```

Potential statuses should include:

| Status                  | Meaning                                               |
| ----------------------- | ----------------------------------------------------- |
| `OK`                    | Complete authorized result                            |
| `NO_EVIDENCE`           | Required evidence unavailable                         |
| `INSUFFICIENT_CONTEXT`  | Required context cannot fit within the budget         |
| `ACCESS_DENIED`         | Requested operation unauthorized                      |
| `UNRESOLVED_CONFLICT`   | Competing assertions require reconciliation           |
| `STALE_VERSION`         | Operation based on obsolete state                     |
| `INVALID_INPUT`         | Input failed validation                               |
| `REQUIRES_VERIFICATION` | Candidate assertion requires appropriate verification |

Returned status information must itself respect access policies; an unauthorized agent should not learn sensitive details merely from an error response.

# **20. Final implementation sequence — Avoiding over-engineering**

The entire evaluation strategy above is our eventual research roadmap. We should not implement everything simultaneously.

1. **Phase 0 — Establish the benchmark contract**

   Define canonical events, assertions, dependencies, roles, queries and hidden ground truth.

   One patient, one revised instruction, twenty evaluation cases.
2. **Phase 1 — Implement deterministic memory primitives**

   Ingestion, versioning, temporal queries, dependency enforcement, permissions and audit operations.

   No LLM required for the first correctness tests.
3. **Phase 2 — Connect the three core agents**

   Use the same local model with three distinct role configurations and credentials.

   No complex autonomous agent framework required.
4. **Phase 3 — Build baseline comparisons**

   Implement full-context, conventional vector RAG and structured temporal retrieval.

   Same data, model and evaluation questions.
5. **Phase 4 — Run the first complete benchmark**

   Generate five synthetic trajectories and exercise all seven required properties.

   Inspect individual failures before scaling.
6. **Phase 5 — Scale the evaluation**

   Expand to the proposed development, validation and held-out datasets.

   1,400 primary held-out test cases under the proposed design.
7. **Phase 6 — External benchmark comparison**

   Adapt LongMemEval and approved synthetic healthcare benchmarks.

   Establish general-purpose and domain-specific comparability.
8. **Phase 7 — Research validation**

   Run ablations, saturation experiments, concurrency tests and local hardware profiling.

   Produce reproducible results and documented limitations.

## **What we should actually build right now**

### **V1 implementation checklist**

0/13

Define canonical synthetic event schema

Create one six-month patient trajectory

Create twenty deterministic evaluation cases

Define three independent agent identities and access scopes

Implement memory ingestion and retrieval

Implement temporal state and revisions

Implement mandatory dependency preservation

Implement authorization and auditing

Implement conflict detection and targeted deletion

Connect the three local agents

Implement a conventional vector RAG baseline

Compare results under multiple context budgets

Document every failed invariant

&#x20;Copy implementation checklist

# **21. Final consolidated research stack**

| Component                             | Selection                                                      |
| ------------------------------------- | -------------------------------------------------------------- |
| Core consumer agents                  | Triage, Monitoring, Coordination                               |
| Clinical update authority             | Simulated authorized source principal                          |
| Agent execution                       | Three independent role configurations                          |
| Core product                          | Governed longitudinal memory harness                           |
| Deployment                            | Entirely local                                                 |
| Initial dataset                       | Team-generated structured synthetic events                     |
| Background data generator             | Synthea or custom local generator                              |
| Primary internal benchmark            | Proposed GLM-Bench                                             |
| Primary external healthcare benchmark | MedMemoryBench                                                 |
| Primary general memory benchmark      | LongMemEval-S cleaned                                          |
| Incremental memory benchmark          | MemoryAgentBench                                               |
| Longitudinal analytical benchmark     | ESL-Bench                                                      |
| Additional conversational benchmark   | LoCoMo                                                         |
| Initial baseline                      | Conventional vector RAG                                        |
| Strong structured baseline            | Temporal relational memory                                     |
| Uncompressed reference                | Full-history context where feasible                            |
| Evaluation methodology                | Deterministic scoring and streaming agent evaluation           |
| Performance analysis                  | Fidelity, governance, compression, latency and local resources |
| Research validation                   | Held-out tests, ablations and adversarial stress tests         |

The external benchmark sources have been checked, but their code, datasets, local evaluation compatibility and model performance have not been executed or experimentally verified for our project. Some official benchmark evaluators may require hosted LLM judges; we would need to replace those with local evaluators and clearly report any protocol changes before comparing published scores.

The proposed dataset sizes, cohort distribution, evaluation thresholds, agent permissions and benchmark name are my recommendations rather than finalized user-approved specifications.

**Our initial milestone should be extremely specific: demonstrate that three independent local AI agents can interact with the same evolving patient memory over six months without silently losing a governing condition, resurfacing an outdated instruction, leaking unauthorized information or corrupting the patient's historical trajectory.**

Once we can demonstrate that against a conventional RAG baseline with reproducible evidence, we will have a working core research product—not merely a collection of healthcare features.