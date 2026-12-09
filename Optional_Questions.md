Note: The entire setup and system is local only.&#x20;

1\. Ingestion - The patient should be able to upload all of his medical records, patient's family history, in any format (multi-modal input). The patient should be able to speak and record and explain his issues via voice enabled mode of explaining his/her medical disease and context, upload the medical records pdfs, images, etc.&#x20;

2\. Processing the raw input into structured records to create a patient's profile locally. And then once we have structured records then we start to create and manage the entire patients medical history in terms of temporal format.

3\. Linking of patients history over the time, building medical diagnosis and causal-effect relationship between all of the diagnosis history. Create a complete map of how multiple diseases connect from one to another and what are the causal relation between all of them.&#x20;

4\. Updation of knowledge based on the user's daily or weekly updates on their self attestment of the care given to the patient and their medicines and individual dosage of those medicines and complete list of the details.&#x20;

5\. Reminders, self approach to remind the patient of near upcoming checkups and prompt the user for regular check ups and diagnosis and analyze their results and updating the knowledge base.&#x20;

6\. Separating queries from active facts that might arise from patients conversations with the AI seeking advice on some new things the patient might be experiencing. Classification of hypothetical queries vs facts.&#x20;

Missing information on the context of the queries, lack of updates from the user on their queries to actively close a case that's been unecessarily kept opened, and based on the issues and diagnosis that patient received from the doc, the model prompts for updates on the case.&#x20;

7. Governance & Security - (optional) Verify the validity of the documents being uploaded, check for tampering via use of generative ai and stuff that can be used to tamper with the values and records of the document being uploaded. A proper validated check of the validated doctor who is diagnosing and treating the patient, check the validity of the document through the identification of doctor license or something so it can be verified that the medical record is authorized by the doctor who is treating the patient.&#x20;
8. Medical records organization - help the user with organizing his physical medical records and arranging them sequentially and with classification of diseases and disorders and diagnosis given to the patient.
9. Adding immutable records for the patient.&#x20;
10. Maintaining the sense of the time and space so that the stale records are updated and prompted the user for newer updated details of their medical records.&#x20;
11. Insurance check and validity as well if possible (optional)
12. Medication and Dosage Management for the patients treatment
13. Emergency context retrieval for cases when the patients in under an emergency situation and the complete medical history (allergies, family medical history, etc) needs to be provided to the doctors performing the surgery or treatment.&#x20;
14. Audit of 2 conflicting info for the diagnosis of patients for the same disease from 2 different medical facilities.
15. Logging of any kind of data (ranging from diet to the emotional and mental well being updates)
16. Need SOTA OCR for conversion of raw messy doctor prescriptions to structured medical prescription record of the patient. Need robust pipeline to for performing OCR on the uploaded images with added Human In The Loop (HITL) because the accuracy and precision of the text extraction via OCR might not be that accurate and might need the patient to correct the extracted details from the handwritten Doctor's Prescription. Will also require strong VLM models for the performing of OCR and also would require fuzzy string matching against a drug database to yield strong results on drug names.
17. Need robustness in the medical treatment details across visits to multiple healthcare providers and care settings and each having different diagnosis and need to evaluate and audit both of extending/conflicting diagnosis of both the healthcare providers.&#x20;
18. Analyze the change in medication dosage and identify the causal - effect relationship between the medication dosage and medical events.&#x20;
19. Complete RAG architecture with evidence backed sourced results and inference.


RESPONSE:

"""
# **Long-Horizon Memory Harness for Chronic Disease Care — Functional and Technical Analysis**

After analyzing all 19 points, I think the project has evolved beyond being a standalone memory subsystem for AI agents.

What you are describing is a **fully local, patient-centric medical intelligence and longitudinal care-management system, powered by a governed memory harness.**

The differentiating factor is that the system does not merely collect medical documents. It continuously constructs, maintains, verifies, revises and retrieves a patient's evolving medical history across years of treatment.

It must understand the distinction between:

- What the patient experienced.
- What the patient believes.
- What the patient asked hypothetically.
- What a caregiver observed.
- What a doctor diagnosed.
- What a doctor prescribed.
- What medication the patient actually consumed.
- What medical evidence supports a conclusion.
- What has subsequently changed.
- What remains uncertain, conflicting or incomplete.

These distinctions are fundamental to the correctness of the entire system.

## **1. Non-negotiable constraint: Entirely local execution**

I am treating your clarification as a **hard architectural constraint**, not a preference for local-first software.

| Component                        | Execution                                 |
| -------------------------------- | ----------------------------------------- |
| Large language models            | Local                                     |
| Vision-language models           | Local                                     |
| Speech-to-text                   | Local                                     |
| OCR and handwriting recognition  | Local                                     |
| Text embeddings                  | Local                                     |
| Reranking models                 | Local                                     |
| Patient databases                | Local                                     |
| Document storage                 | Local                                     |
| Knowledge graphs                 | Local                                     |
| Medical knowledge bases          | Locally stored                            |
| Agent orchestration              | Local                                     |
| RAG and inference                | Local                                     |
| Reminder scheduling              | Local                                     |
| Authentication and authorization | Local                                     |
| Encryption and key management    | Local                                     |
| Auditing                         | Local                                     |
| Backups and recovery             | Local or patient-controlled offline media |
| Telemetry                        | Local only                                |

No patient information, prompts, embeddings, images, audio recordings, extracted prescriptions or inference requests should be transmitted to external servers.

External reference datasets, models and medical terminology databases can be acquired beforehand and imported as offline packages. However, the running system must not depend on internet connectivity.

This creates limitations for real-time doctor registration checks, insurance eligibility verification and remote caregiver synchronization. We must explicitly account for those rather than silently introduce cloud dependencies.

# **2. Understanding the complete system**

Your 19 points can be consolidated into 12 interconnected subsystems without discarding any of the proposed capabilities.

## **Patient-centric intelligence architecture**

01 — Multimodal information acquisition

Voice

Documents

Images

Text

**02 — Extraction and human verification**

OCR · VLM · ASR · Entity extraction · Normalization · HITL

**03 — Structured patient profile**

Diagnoses · Observations · Medications · History · Evidence

## **04 — Governed Longitudinal Memory Harness**

Temporal memory

Revision management

Evidence and provenance

Immutable event history

Relationship mapping

Conflict detection

Access governance

Retention and deletion

05 — Medication management

Prescriptions, dosage and adherence

06 — Clinical relationship intelligence

Trajectories and evidence-qualified associations

07 — Case management

Unresolved symptoms and queries

08 — Proactive coordination

Reminders and follow-ups

09 — Record organization

Physical and digital records

10 — Emergency retrieval

Authorized critical information

11 — Authenticity inspection

Document and source verification

12 — Evidence-backed RAG

Grounded retrieval and explanations

**Patient · Family · Caregivers · Clinicians**

Purpose-specific interfaces and governed information access

The memory harness remains the foundation. Everything else either contributes information to it, verifies information within it, or consumes its governed outputs.

# **3. Detailed analysis of all 19 proposed capabilities**

## **3.1 Multimodal patient information ingestion**

**Your point 1 — Core requirement**

The patient should not have to understand the internal data model or manually enter hundreds of medical fields.

The system should accept information in its natural form.

| Input modality    | Examples                                               |
| ----------------- | ------------------------------------------------------ |
| PDF               | Laboratory reports, discharge summaries, prescriptions |
| Scanned documents | Historical paper-based records                         |
| Photographs       | Handwritten prescriptions, medicine packaging          |
| Audio             | Patient narrating symptoms or medical history          |
| Text              | Daily observations and conversational updates          |
| Structured data   | CSV, JSON, compatible FHIR records                     |
| Spreadsheets      | Historical measurement logs                            |
| Medical exports   | Supported DICOM files and device-generated reports     |
| Family history    | Structured forms, documents and verbal narratives      |

### **Ingestion pipeline**

1

**Raw input acquisition**

Capture original file, audio or text

2

**File and modality identification**

Detect format, document type and language

3

**Quality assessment**

Identify blur, missing pages, unreadable text or corrupt files

4

**Local extraction**

OCR, VLM, PDF parsing or speech recognition

5

**Medical entity extraction**

Medicines, diagnoses, values, dates and instructions

6

**Validation and reconciliation**

Check units, identity, duplicates and conflicting information

7

**Human verification**

Review uncertain and safety-critical fields

8

**Governed memory admission**

Store accepted assertions with evidence and temporal context

### **Important additional requirements**

The ingestion system must handle mixed-language conversations, incomplete dates, duplicate reports, records belonging to different family members, multiple documents uploaded together, partially readable prescriptions and corrections to earlier uploads.

The original document must remain linked to every derived assertion for as long as authorized retention permits.

Also, accepting DICOM files for organization and metadata retrieval is different from autonomously interpreting medical scans. The latter would require a separate clinically validated capability.

**Feasibility:** High for bounded formats; variable for noisy handwriting, audio and highly unstructured medical documents.

## **3.2 Structured patient profile and temporal medical history**

**Your point 2 — Foundational requirement**

A patient profile cannot be represented adequately by a single JSON document containing current diseases and medicines.

It requires multiple interconnected record types.

| Entity                    | Information maintained                               |
| ------------------------- | ---------------------------------------------------- |
| Patient                   | Identity, demographics and preferences               |
| Family member             | Relationship and relevant family history             |
| Practitioner              | Doctor identity and documented credentials           |
| Healthcare facility       | Hospital, clinic or laboratory                       |
| Encounter                 | Consultation, admission or follow-up                 |
| Condition                 | Diagnosed, suspected, revised or resolved condition  |
| Observation               | Symptoms, vital signs and measurements               |
| Diagnostic report         | Investigations and their findings                    |
| Medication                | Ingredient, brand, strength and formulation          |
| Prescription              | Documented prescribing instruction                   |
| Medication administration | Recorded consumption or administration               |
| Allergy                   | Substance, reported reaction and verification status |
| Procedure                 | Historical treatment or procedure                    |
| Care plan                 | Documented instructions and monitoring requirements  |
| Case                      | Unresolved concern or information gap                |
| Appointment               | Planned consultation or investigation                |
| Evidence                  | Original source supporting an assertion              |
| Revision                  | Correction, supersession or retraction               |
| Conflict                  | Incompatible or unresolved assertions                |
| Consent                   | Authorized access and purpose                        |
| Audit event               | Attributable system operation                        |

We should use HL7 FHIR as a reference for healthcare terminology and interoperability rather than inventing every clinical entity from scratch. FHIR already differentiates medication-related events, clinical resources and provenance. Our temporal memory and governance layer would extend beyond basic resource storage.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.hl7.org\&sz=32)

FHIR v5.0.0+2



### **Temporal representation**

Every relevant record should distinguish several timestamps.

| Timestamp          | Meaning                                     |
| ------------------ | ------------------------------------------- |
| Occurrence time    | When the event actually happened            |
| Effective time     | When the instruction became applicable      |
| End of validity    | When it stopped being applicable            |
| Documentation time | When it was recorded                        |
| Ingestion time     | When our system received it                 |
| Verification time  | When the extracted information was reviewed |
| Revision time      | When its previous interpretation changed    |

For example, a prescription dated January might be uploaded in March, take effect in February and subsequently be discontinued in April.

The system must not treat March as the medication's starting date simply because that was when the document was uploaded.

This is where **bitemporal data modeling**, event histories and explicit validity intervals become particularly relevant.

**Feasibility:** High, provided the underlying representation is designed correctly.

## **3.3 Longitudinal disease mapping and causal relationships**

**Your point 3 — Major research opportunity**

This is one of the most ambitious capabilities in your proposal.

The system should create an interconnected medical history rather than isolated lists of diseases.

However, we need to distinguish three fundamentally different kinds of relationships.

Layer A — Patient-specific documented evidence

A relationship explicitly recorded by a treating clinician, with its supporting document.

Layer B — General medical knowledge

A relationship supported by an imported medical reference, but not necessarily established for this patient.

Layer C — Patient-specific hypotheses

A possible relationship suggested by temporal patterns or available observations, requiring further evidence.

These layers must never be merged indiscriminately.

### **Proposed medical relationship graph**

Illustrative relationship model using fictional clinical entities.

Every relationship should be typed.

| Relationship           | Meaning                                                 |
| ---------------------- | ------------------------------------------------------- |
| `DIAGNOSED_DURING`     | Condition recorded during a particular encounter        |
| `SUPPORTED_BY`         | Assertion linked to supporting evidence                 |
| `PRESCRIBED_FOR`       | Documented medication indication                        |
| `COEXISTS_WITH`        | Conditions present concurrently                         |
| `PRECEDES`             | One event occurred before another                       |
| `FOLLOWS`              | One event occurred after another                        |
| `SUPERSEDES`           | New information explicitly replaces earlier information |
| `CONTRADICTS`          | Assertions are incompatible                             |
| `DOCUMENTED_CAUSE_OF`  | A causal attribution recorded by a clinician            |
| `ASSOCIATED_WITH`      | An observed or referenced association                   |
| `POSSIBLE_CONTRIBUTOR` | Unverified causal hypothesis                            |

### **Critical scientific limitation**

Temporal ordering is not sufficient to prove causation.

If a patient develops symptom B after disease A, we cannot automatically conclude that A caused B. Both could have an underlying cause, or their relationship could be coincidental.

Longitudinal causal inference requires appropriate data, assumptions, confounder handling and a defensible causal identification strategy. Even repeated measurements do not independently establish causation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://link.springer.com\&sz=32)

Springer+2



The system can build a powerful **evidence-qualified clinical relationship graph**, but it must not fabricate a complete causal explanation of a patient's diseases.

**Feasibility:** High for documented relationship mapping; research-intensive for causal inference.

## **3.4 Continuous knowledge-base updates through self-attestation**

**Your point 4 — Core continuous-care capability**

A prescription and the patient's actual behaviour are separate information entities.

A doctor might prescribe a medication regularly, while a patient may report missing several doses.

Both records must coexist.

| Information type                                | Authority                         |
| ----------------------------------------------- | --------------------------------- |
| Medication prescribed                           | Prescribing clinician             |
| Medication dispensed                            | Pharmacy record                   |
| Medication reportedly consumed                  | Patient or caregiver attestation  |
| Medication administration                       | Attributed administration record  |
| Medication discontinued                         | Documented authorized instruction |
| Patient independently stopped taking medication | Patient-reported behaviour        |

FHIR similarly distinguishes medication-related requests, statements and administration events rather than treating them as one interchangeable record.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://hl7.org\&sz=32)

FHIR v5.0.0+1



The patient or caregiver should be able to provide daily or weekly updates through natural conversation.

For example:

> I took my morning medicines yesterday but forgot one of my evening tablets. I also experienced some dizziness in the afternoon.

The system should generate separate candidate records:

| Extracted information                         | Representation                   |
| --------------------------------------------- | -------------------------------- |
| Morning medication consumed                   | Self-reported administration     |
| Evening tablet missed                         | Self-reported missed dose        |
| Specific missed tablet                        | Unknown — clarification required |
| Dizziness                                     | Patient-reported symptom         |
| Occurrence                                    | Yesterday afternoon              |
| Relationship between medication and dizziness | Not established                  |

The update must never silently change the clinician-issued prescription.

### **Additional intelligence**

The system should identify incomplete attestations, conflicting caregiver accounts, missing medication details, gaps in reporting and inconsistent dates.

Not reporting a missed dose does not establish that a dose was taken. Similarly, absence of a symptom update does not establish that the symptom has resolved.

**Feasibility:** High.

## **3.5 Proactive reminders and longitudinal follow-ups**

**Your point 5 — Proactive care coordination**

The system should be capable of initiating local notifications rather than waiting for the patient to ask every time.

However, reminders must be classified according to their source.

| Reminder                | Trigger                                            |
| ----------------------- | -------------------------------------------------- |
| Medication reminder     | Verified active prescription schedule              |
| Upcoming appointment    | Recorded appointment                               |
| Scheduled investigation | Documented clinician order                         |
| Follow-up consultation  | Documented follow-up date                          |
| Prescription renewal    | Recorded supply or prescription expiry information |
| Case follow-up          | Unresolved patient-reported concern                |
| Record freshness        | Missing or outdated information                    |
| Daily health logging    | Patient-configured schedule                        |
| Caregiver handover      | Scheduled responsibility transition                |
| Clarification reminder  | An unresolved extraction or record conflict        |

### **Reminder lifecycle**

Verified trigger or user-configured schedule

Local reminder scheduled

Completed

Postponed

Not acknowledged

Record outcome and update task state

The system can remind patients about clinician-established checkups or ask whether an appointment has taken place. It should not independently invent a medical testing schedule or change the frequency of treatment.

Local notifications also depend on the device being powered, available and permitted by the operating system to execute scheduled tasks.

**Feasibility:** High.

## **3.6 Separating hypothetical queries from active medical facts**

**Your point 6 — One of the strongest research contributions**

This is a much deeper issue than ordinary intent classification.

A conversational healthcare system that automatically stores everything discussed with the patient as medical history will eventually contaminate its own memory.

Consider the following statements.

| Patient statement                                  | Correct interpretation                     | Update patient medical state?                 |
| -------------------------------------------------- | ------------------------------------------ | --------------------------------------------- |
| What happens if someone has diabetes?              | General medical query                      | No                                            |
| Could I have diabetes?                             | Personal concern or hypothetical diagnosis | No confirmed diagnosis                        |
| My father has diabetes.                            | Reported family history                    | Yes, as family history                        |
| My doctor diagnosed me with diabetes yesterday.    | Patient-reported diagnosis                 | Yes, as unverified patient report             |
| Here is my doctor's diagnostic report.             | Documentary evidence                       | After extraction and verification             |
| I have been experiencing headaches for three days. | Patient-reported symptom                   | Yes                                           |
| What if I stop taking my medication?               | Hypothetical treatment query               | No medication change                          |
| I stopped taking my medication yesterday.          | Patient-reported behaviour                 | Yes, but not as an authorized discontinuation |
| I no longer experience headaches.                  | Patient-reported symptom update            | Yes, with attribution                         |
| My friend experiences these symptoms.              | Third-party information                    | No patient medical-state update               |

### **Conversational memory admission firewall**

Patient–AI conversation

Intent · Subject · Assertion · Temporality · Modality

Hypothetical query

No clinical assertion

General knowledge

No patient-state mutation

Patient observation

Self-reported assertion

Documented finding

Evidence-linked candidate

Third-party information

Correct subject association

Ambiguous statement

Clarification required

Authorized and validated memory update

The classifier must identify subject identity, negation, uncertainty, hypothetical language, historical references, planned actions, reported speech and the authority behind an assertion.

A single message can contain several different assertion types. The system must classify individual assertions, not merely label an entire message.

### **Interactive example of memory admission**

Select an example patient statement

What if I have kidney disease?

My father has kidney disease.

I have been experiencing dizziness since Monday.

My doctor told me to stop medicine A.

I wonder whether medicine A causes dizziness.

My signed prescription says medicine A was discontinued.

I never had an allergic reaction to medicine B.

Classification

## **Hypothetical concern**

Memory admission

**No confirmed condition**

No fact admission

System behaviourAnswer the question or offer to track the concern.

### **3.6.1 Persistent case management**

Your observation about cases remaining unnecessarily open is particularly important.

A patient may report a concern in January, consult a doctor in February and never return to the original AI conversation. The system cannot assume the concern is still active, but it cannot assume resolution either.

We need a formal case lifecycle.

Every case requires an opening reason, linked observations, missing information, responsible participant, follow-up policy, current status, closure reason and revision history.

A case can be administratively closed by the user without representing its underlying medical condition as clinically resolved.

**Feasibility:** High for structured case management; challenging for consistently accurate conversational assertion classification.

**Research value:** Very high.

## **3.7 Document authenticity, doctor verification and security**

**Your point 7 — Mixed mandatory and optional requirements**

I would separate this into four independent problems.

| Verification layer    | Question                                                     |
| --------------------- | ------------------------------------------------------------ |
| File integrity        | Has the file changed since it was ingested?                  |
| Document authenticity | Was the document genuinely issued by its claimed source?     |
| Practitioner identity | Is the named practitioner a registered medical professional? |
| Clinical correctness  | Is the medical information itself accurate?                  |

Success at one layer does not establish success at the other layers.

### **A. Document integrity**

At ingestion, the system can calculate a cryptographic hash, assign a unique document identifier, retain the original bytes, record the ingestion event and detect subsequent modifications.

This establishes integrity from the point of ingestion, not whether the document was already manipulated beforehand.

### **B. Tampering and forgery detection**

The local inspection pipeline could examine:

| Inspection            | Potential finding                                         |
| --------------------- | --------------------------------------------------------- |
| PDF metadata          | Unexpected editing software or timestamps                 |
| Image forensics       | Inconsistent compression patterns                         |
| Text alignment        | Suspicious value substitutions                            |
| Font consistency      | Inconsistent inserted characters                          |
| Layout consistency    | Deviations from expected document structure               |
| QR inspection         | Encoded information inconsistent with printed information |
| Digital signature     | Signature missing, invalid or unverifiable                |
| Historical comparison | Unexpected differences from an earlier document version   |

Generative-AI tampering detection should only provide indicators of suspicious manipulation.

An AI detector cannot reliably certify that a document is genuine simply because it failed to detect manipulation.

### **C. Practitioner verification**

India's National Medical Commission maintains practitioner registration information through its medical registers.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://nmc.org.in\&sz=32)

National Medical Commission+1



For a strictly offline system, verification is limited to locally imported, trusted registration data or certificates.

| Check                                              | Fully offline feasibility                                                 |
| -------------------------------------------------- | ------------------------------------------------------------------------- |
| Extract doctor name                                | Yes                                                                       |
| Extract registration number                        | Yes                                                                       |
| Validate registration-number format                | Yes, where known                                                          |
| Match against a trusted local register             | Conditional on data availability                                          |
| Verify a supported digital signature               | Conditional on trusted local keys and certificates                        |
| Check current registration or revocation status    | No guarantee using stale offline data                                     |
| Confirm the doctor authored an unsigned photograph | Not reliably possible                                                     |
| Verify a live hospital-issued record               | Requires external verification or suitable offline cryptographic evidence |

A valid registration number alone does not prove that the practitioner issued a particular document.

FHIR's Provenance resource supports digital signatures for integrity verification and attribution. That is a useful standards-based reference for digitally signed records.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://hl7.org\&sz=32)

FHIR v5.0.0+1



### **D. Governance and security**

Although you marked this point optional, only the advanced authenticity and live credential-verification features should be optional.

The original problem statement makes access governance, auditing, retention and deletion mandatory.

Therefore, local encryption, access isolation, authenticated users, authorization checks, audit trails and governed deletion are **core requirements**, not extensions.

**Feasibility:** High for local security and integrity checking; limited for proving the origin of unsigned records.

## **3.8 Physical and digital medical record organization**

**Your point 8 — Strong practical usability feature**

This addresses an everyday problem that many technically sophisticated healthcare platforms overlook.

Patients often possess years of physical files with prescriptions, investigations and reports mixed together.

The system could function as a **digital index of the patient's physical medical archive**.

## **Illustrative medical archive**

Example indexing system for physical and digital records

**Diabetes**

32 documents

Prescriptions

Laboratory reports

Consultation records

**Cardiovascular**

18 documents

ECG reports

Prescriptions

Consultation records

**Kidney health**

24 documents

Investigations

Specialist reports

Care instructions

**General medical history**

11 documents

Discharge summaries

Vaccination records

Other documents

All document counts are fictional examples.

Each document can receive a printable identifier, such as `DOC-2025-0042`.

The system can tell the patient where the physical copy belongs, which folder contains it, its sequence within an encounter, whether pages are missing and which earlier documents are related.

Classification must support multiple labels because one investigation may be relevant to several diseases. We should not duplicate the same document into multiple authoritative records.

**Feasibility:** Very high.

## **3.9 Immutable patient records and historical revisions**

**Your point 9 — Fundamental memory guarantee**

The system must distinguish **an immutable history of recorded events** from **the current interpretation of those events**.

Consider a fictional example:

Medication record lifecycle

1. **Event E001 — Original prescription**

   Medication A prescribed at dose D1.
2. **Event E002 — Authorized dosage revision**

   Dose D1 superseded by dose D2.

   Original prescription remains in historical memory.
3. **Event E003 — Discontinuation**

   Medication A documented as discontinued.
4. **Current materialized state**

   Medication A is no longer represented as an active prescription.

The system should allow corrections through new attributable revision events rather than ordinary silent overwrites.

Potential implementation principles include append-only event histories, versioned assertions, cryptographic integrity checks, transactional writes and reproducible current-state projections.

### **Important conflict with deletion requirements**

Absolute immutability of all data forever would violate the original PS's targeted deletion and retention requirements.

We must instead implement:

**Immutability against unauthorized or silent alteration during retention, combined with explicitly authorized and auditable deletion.**

When information is deleted, the system should remove or invalidate affected content in document storage, embeddings, knowledge graphs, summaries, caches and managed backups.

Audit records should retain only permissible information needed to establish that an authorized operation occurred.

**Feasibility:** High, but requires careful design of storage and retention semantics.

## **3.10 Temporal awareness, spatial context and stale information**

**Your point 10 — Essential long-horizon intelligence**

The system must understand not only when information was recorded but whether its current validity remains established.

However, old information is not necessarily stale.

| Information               | Temporal behaviour                                                   |
| ------------------------- | -------------------------------------------------------------------- |
| Historical surgery        | A historical event that does not expire                              |
| Allergy history           | Safety-relevant information until appropriately corrected or revised |
| Active medication         | Applicable until documented validity ends or revision occurs         |
| Temporary prescription    | Bounded by documented duration or conditions                         |
| Laboratory result         | Historical measurement, not automatically the current value          |
| Home measurement          | Point-in-time observation                                            |
| Appointment               | Scheduled event with a lifecycle                                     |
| Symptom                   | May remain unresolved without subsequent information                 |
| Practitioner registration | Verification status as of a particular reference date                |
| Insurance policy          | Defined coverage and validity period                                 |

The system must distinguish:

- An old but still valid instruction.
- An explicitly expired instruction.
- A superseded instruction.
- A missing recent observation.
- An observation that has never been collected.
- Information whose current applicability is unknown.

### **Spatial and care-setting awareness**

Location should represent the relevant healthcare context, not continuous GPS surveillance.

For example, a blood-pressure observation recorded at home is distinguishable from one recorded at a clinic. An inpatient medication order must be associated with its care episode rather than automatically interpreted as a home-care prescription.

The relevant context may include the facility, encounter, department, home-care setting, measurement circumstances and source device.

**Feasibility:** High.

## **3.11 Insurance documentation and validity**

**Your point 11 — Optional administrative capability**

Insurance management can reduce additional administrative workload for patients and families.

| Capability                             | Local feasibility                             |
| -------------------------------------- | --------------------------------------------- |
| Store insurance policy documents       | High                                          |
| Extract policy number and insurer      | High                                          |
| Extract recorded coverage dates        | High                                          |
| Organize claim documents               | High                                          |
| Identify missing claim documents       | Conditional on locally available requirements |
| Extract exclusions and waiting periods | Possible, with verification                   |
| Remind users about policy renewal      | High                                          |
| Search historical claims               | High                                          |
| Explain documented coverage clauses    | Possible with source-backed extraction        |
| Verify live policy status              | Not independently possible offline            |
| Confirm actual treatment eligibility   | Requires authoritative insurer confirmation   |
| Guarantee claim acceptance             | Not possible                                  |

The system can accurately present what an imported policy document states. It cannot establish whether the insurer has subsequently changed or cancelled coverage unless newer authoritative information is imported.

This should be a separate bounded administrative module rather than part of the core clinical memory engine.

**Research priority:** Low relative to the original PS.

## **3.12 Medication and dosage management**

**Your point 12 — Safety-critical core subsystem**

Medication management requires considerably more than reminders and an editable medication list.

Each prescription needs structured representation of its individual fields.

| Field               | Description                                         |
| ------------------- | --------------------------------------------------- |
| Medication identity | Brand and standardized ingredient where established |
| Strength            | Strength per unit or concentration                  |
| Dose                | Amount intended for administration                  |
| Dose unit           | mg, mL, units or other applicable unit              |
| Formulation         | Tablet, capsule, injection, solution, etc.          |
| Route               | Documented administration route                     |
| Frequency           | Documented schedule                                 |
| Timing              | Relevant timing instructions                        |
| Duration            | Prescribed course or validity period                |
| Indication          | Documented reason for prescribing                   |
| Conditions          | Rules governing applicability                       |
| Exceptions          | Explicitly authorized exceptions                    |
| Prescriber          | Attributed clinical authority                       |
| Source              | Prescription or supporting clinical record          |
| Status              | Active, stopped, expired, superseded or unresolved  |
| Verification status | Degree and method of verification                   |

One particularly important requirement is distinguishing **medication strength from administered dosage**.

A tablet's strength and the quantity the patient has been instructed to consume are not interchangeable.

### **Medication state management**

**Prescription recorded**

Source-backed prescribing instruction

**Active medication record**

Validated instruction and applicable conditions

Administration

Reported or recorded

Revision

New instruction

Discontinuation

Documented end

**Reconciled longitudinal medication history**

The engine should detect potential duplicate entries, ambiguous brand names, inconsistent strengths, conflicting schedules, missing units and outdated prescriptions.

These detections should trigger reconciliation and verification, not autonomous changes to dosage or treatment.

**Feasibility:** High for record management; safety-critical for normalization and verification.

## **3.13 Emergency context retrieval**

**Your point 13 — High-impact patient-facing capability**

During an emergency, the clinician should not have to read hundreds of historical documents to find the most relevant information.

We should create an **Emergency Medical Context Package**.

## **Emergency medical context**

Illustrative synthetic patient · Authorized view

Documented allergy history

Substance X — previous reaction recorded.

Source: Synthetic hospital record E-021

**Currently recorded conditions**

Condition A · Condition B · Condition C

Last reconciled: 5 December 2026

**Medication information**

2 recorded active prescriptions; 1 unresolved medication discrepancy.

Individual instructions and original sources available.

**Previous procedures**

1 documented surgery and 2 historical admissions.

**Critical information gaps**

Recent medication administration history incomplete.

Absence of a record is not confirmation that an event did not occur.

Package status

Reconciliation pending

The actual package should provide patient identification, documented allergies, active and uncertain medication information, relevant diagnoses, previous adverse reactions, relevant procedures, recent investigations, relevant family history, emergency contacts, unresolved discrepancies and source references.

### **Strictly local accessibility problem**

If the only device is locked, damaged, lost or unavailable during the emergency, the information may be inaccessible.

Potential local-only solutions include an offline emergency profile, a narrowly scoped printable emergency card, patient-authorized QR information, an encrypted export or predefined emergency access on the device.

There is an important trade-off between making information accessible in an emergency and exposing sensitive information to unauthorized individuals.

Emergency access must have an explicit scope and an auditable policy.

**Feasibility:** High, with a well-defined device availability and emergency access model.

## **3.14 Auditing conflicting diagnoses from different providers**

**Your point 14 — Core research requirement**

A patient may visit two different healthcare facilities and receive apparently incompatible assessments.

A naïve system may:

- Select the latest diagnosis.
- Select the most frequently mentioned diagnosis.
- Select the diagnosis associated with the highest model confidence.
- Merge both into one statement.
- Arbitrarily decide which doctor is correct.

None of those is a reliable general reconciliation policy.

### **Proposed conflict inspection interface**

## **Clinical assertion conflict**

Unresolved

Synthetic case CF-001

**Facility A**

12 February 2026

Assessment X

Recorded as a working diagnosis.

Supporting evidence: Report R-014Authority: Practitioner A

**Facility B**

21 March 2026

Assessment Y

Alternative assessment recorded.

Supporting evidence: Report R-027Authority: Practitioner B

**Conflict analysis**

The assertions may be incompatible, but the second document does not explicitly retract or supersede the first.

**System action**

Preserve both assertions, their evidence and temporal context. Request appropriate clinical reconciliation before treating either as the sole confirmed diagnosis.

The conflict engine must distinguish genuine contradictions from changes over time, different diagnostic specificity, complementary findings, provisional versus confirmed assessments, and differences in clinical context.

**Feasibility:** High for explicitly modeled contradictions; harder for semantic conflict detection across free-text clinical notes.

**Research value:** Very high.

## **3.15 Continuous patient lifestyle and wellbeing logging**

**Your point 15 — Longitudinal observation layer**

The patient's medical history is not limited to prescriptions and hospital visits.

The system should support everyday observations that may be relevant during future consultations.

| Domain                 | Example records                                  |
| ---------------------- | ------------------------------------------------ |
| Nutrition              | Meals, dietary habits, appetite                  |
| Hydration              | Reported fluid intake                            |
| Sleep                  | Duration, interruptions, perceived quality       |
| Physical activity      | Exercise, walking, mobility                      |
| Emotional wellbeing    | Reported stress, mood and concerns               |
| Mental wellbeing       | Patient-reported experiences                     |
| Pain                   | Location, severity and duration                  |
| Symptoms               | Frequency, onset and circumstances               |
| Vital signs            | Blood pressure, pulse and temperature            |
| Measurements           | Weight, glucose and other available measurements |
| Medication experiences | Adherence and reported adverse effects           |
| Functional ability     | Daily activities and limitations                 |
| Environmental context  | Relevant travel, exposure and routine changes    |

### **Avoiding memory overload**

This subsystem could produce thousands of observations over several years.

The memory harness must support different storage and retrieval granularities:

| Granularity        | Example                                                       |
| ------------------ | ------------------------------------------------------------- |
| Raw event          | Individual timestamped observation                            |
| Daily summary      | Aggregated observations for a day                             |
| Weekly summary     | Longer-term pattern                                           |
| Monthly trajectory | Changes over an extended period                               |
| Significant event  | Source-linked unusual observation                             |
| Care episode       | Observations grouped around a particular encounter or concern |

Aggregates should preserve their measurement windows, contributing observations, missingness and calculation methods.

Subjective emotional reports must not automatically become psychiatric diagnoses, and missing daily logs must not be treated as evidence of wellbeing.

**Feasibility:** High.

## **3.16 SOTA OCR, VLMs, fuzzy drug matching and Human-in-the-Loop**

**Your point 16 — One of the most difficult engineering components**

I completely agree that conventional OCR alone is insufficient for the proposed system.

Medical prescriptions present a substantially harder problem than ordinary document digitization because even a single misrecognized character, decimal point, strength or unit can change the meaning of an instruction.

Recent research has benchmarked open-weight vision-language models such as olmOCR-7B, Qwen2.5-VL and Moondream2 for handwritten medication recognition. Other comparative studies evaluate recognition of medication names, dosage, frequency and route, and emphasize the continued importance of human oversight.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://doi.org\&sz=32)

DOI+2



We should therefore build a **multistage medical document understanding pipeline**, not select one OCR model and trust its output.

### **A. Complete OCR and document-processing pipeline**

01

Image acquisition and quality assessment

Resolution, blur, orientation, shadows, missing regions

02

Image preprocessing

Deskewing, perspective correction, denoising and contrast enhancement

03

Document classification

Printed prescription, handwritten prescription, report or mixed document

04

Layout analysis

Headers, text regions, tables, medicine rows and stamps

05

Parallel extraction

Dedicated OCR, handwriting recognition and local VLM

06

Extraction reconciliation

Compare outputs and identify disagreements

07

Medical entity recognition

Medication, strength, dose, frequency, route and duration

08

Local terminology matching

Drug catalog, aliases, formulations and candidate generation

09

Safety-critical validation

Units, decimal values, ambiguity and cross-field consistency

10

Human-in-the-Loop verification

Source image, candidate values and correction interface

11

Evidence-linked structured record

Verified fields, document regions, provenance and revisions

### **B. Technologies and model families to benchmark**

These are candidate technology families, not a verified ranking of the best-performing models as of today.

| Component                  | Candidates                                                          |
| -------------------------- | ------------------------------------------------------------------- |
| Native PDF parsing         | PyMuPDF, PDFium                                                     |
| Image preprocessing        | OpenCV                                                              |
| General OCR                | PaddleOCR, Tesseract                                                |
| Handwriting recognition    | TrOCR and specialized handwriting models                            |
| Document understanding     | Docling, layout-aware extraction models                             |
| Vision-language extraction | Locally deployable Qwen-VL models, olmOCR and other compatible VLMs |
| Speech recognition         | Whisper, faster-whisper, whisper.cpp                                |
| Medical entity extraction  | Local clinical NLP models and constrained LLM extraction            |
| Fuzzy string matching      | RapidFuzz, Levenshtein distance, character n-grams                  |
| Terminology normalization  | Locally imported medical and drug terminology                       |
| Structured output          | Schema-constrained generation and deterministic validation          |

We should benchmark these on the actual task instead of selecting a model based on general OCR leaderboards.

A model that performs well on books, receipts or printed documents does not necessarily perform well on handwritten Indian medical prescriptions.

### **C. Fuzzy drug-name recognition**

We need a locally stored drug database containing more than medication names.

| Database field        | Purpose                            |
| --------------------- | ---------------------------------- |
| Brand name            | Match prescribed commercial names  |
| Generic name          | Map to active ingredients          |
| Manufacturer          | Distinguish relevant products      |
| Active ingredients    | Handle combinations                |
| Strength              | Match documented product strength  |
| Dosage form           | Tablet, solution, capsule, etc.    |
| Route                 | Disambiguation and validation      |
| Alternative spellings | Improve candidate retrieval        |
| Market or region      | Prioritize relevant local products |
| Reference version     | Track database freshness           |

The matching process should generate ranked candidates without silently replacing the OCR result with the closest drug name.

### **Illustrative prescription reconciliation**

All medication names and values in this demonstration are fictional.

OCR output A

Neravex 25 mg

VLM output B

Neravex 20 mg

**Medication name**

Candidate matched

**Strength**

Unresolved

The system must not choose a strength merely because one candidate has a higher string-similarity score.

Seek reliable confirmation before activating the prescription record.

Fuzzy matching can improve recall but also introduce dangerous false matches. Drug identity, strength, dosage and route must be validated independently.

A similarity score is not a calibrated probability that a medication has been correctly identified.

### **D. Human-in-the-Loop verification**

The verification interface should display the original document region alongside each extracted field, alternative extraction candidates, uncertainty indicators and an editable correction.

There must also be an option to mark a field as unreadable or unknown.

A patient confirming that the extracted text matches a document is **transcription verification**, not clinical verification of the treatment. If the patient cannot reliably interpret the prescription, confirmation should come from an appropriate clinician or pharmacist.

### **E. OCR evaluation metrics**

| Metric                        | What it measures                                              |
| ----------------------------- | ------------------------------------------------------------- |
| Character Error Rate (CER)    | Character-level recognition error                             |
| Word Error Rate (WER)         | Word-level recognition error                                  |
| Drug entity precision         | Proportion of extracted drug identities that are correct      |
| Drug entity recall            | Proportion of actual drug identities recovered                |
| Strength exact-match accuracy | Correct recognition of product strength                       |
| Dosage exact-match accuracy   | Correct recognition of administered dose                      |
| Unit accuracy                 | Correct extraction of units                                   |
| Frequency accuracy            | Correct extraction of schedules                               |
| Route accuracy                | Correct extraction of administration route                    |
| Field omission rate           | Required information missing from extraction                  |
| Hallucination rate            | Information fabricated despite absence from the document      |
| False acceptance rate         | Incorrect fields admitted without appropriate review          |
| Abstention rate               | Fields deliberately withheld because of uncertainty           |
| HITL correction rate          | Frequency and nature of human corrections                     |
| Prescription exact-match rate | Proportion of prescriptions with every required field correct |

The prescription exact-match rate is especially important. High average field accuracy can conceal serious errors in complete records.

### **Why individual OCR accuracy is insufficient**

Illustrative probability calculation assuming independent field errors.

Accuracy per field

**99.0%**

Fields per prescription

**10**

All fields correct

# **90.44%**

At least one field incorrect

# **9.56%**

This is a mathematical illustration, not a measured OCR benchmark. Actual field errors can be correlated.

**Feasibility:** High for constructing the pipeline; uncertain for achieving sufficiently low error rates on genuinely difficult handwritten prescriptions.

**Research value:** Very high.

## **3.17 Cross-provider treatment continuity and reconciliation**

**Your point 17 — Broader than point 14**

Point 14 concerns conflicting medical assessments. Point 17 is about maintaining continuity across an entire distributed healthcare ecosystem.

This deserves a dedicated subsystem.

A patient's primary physician, specialist, hospital, laboratory and home-care nurse may all operate independently.

We need to preserve the scope of every care episode.

| Reconciliation domain | Potential conflict                                     |
| --------------------- | ------------------------------------------------------ |
| Diagnoses             | Different assessments of the same condition            |
| Medications           | Different active instructions                          |
| Dosage                | Incompatible dosage schedules                          |
| Investigations        | Duplicate or amended reports                           |
| Care plans            | Different restrictions or follow-up requirements       |
| Allergies             | Inconsistent allergy declarations                      |
| Patient identity      | Different identifiers across providers                 |
| Symptoms              | Different accounts of the same episode                 |
| Clinical status       | Different interpretations of resolution or progression |
| Pending actions       | Unclear ownership across institutions                  |

The system needs to understand whether new information is an extension, a refinement, an explicit revision, a different clinical interpretation or an unresolved contradiction.

### **The shared-state problem**

A single shared patient state does not mean every participant must agree with every assertion.

It means that agreement, disagreement, provenance and uncertainty are represented consistently.

**Feasibility:** High for explicitly structured records; research-intensive for automated semantic reconciliation.

## **3.18 Medication dosage changes and causal-effect analysis**

**Your point 18 — Advanced longitudinal analytics**

This can be one of the most meaningful uses of the patient's historical data.

The system can construct temporal relationships between documented medication changes and subsequent patient observations.

For example, consider the following synthetic trajectory.

### **Illustrative medication-change analysis**

Fictional normalized medication dose and symptom scores — not clinical guidance or observed patient data.

Documented relative doseReported symptom score

02468W1W2W3W4W5W6W7W8W9W10

Documented dosage change

**Week 5**

Increase in reported symptoms

**Week 6**

**Permissible conclusion**

The increase in reported symptom scores occurred after the documented dosage change.

**Not established**

That the dosage change caused the symptoms.

The system should examine medication exposure periods, prescribed versus reported actual dosage, observations before and after a change, concurrent medication changes, existing disease trajectory, adherence gaps, lifestyle changes and missing evidence.

### **Analytics hierarchy**

| Level | Technique                    | Output                                                                                  |
| ----- | ---------------------------- | --------------------------------------------------------------------------------------- |
| L1    | Temporal alignment           | Events that occurred before or after a change                                           |
| L2    | Descriptive statistics       | Changes in observations over defined windows                                            |
| L3    | Change-point detection       | Candidate shifts in longitudinal patterns                                               |
| L4    | Association analysis         | Statistical relationships under stated assumptions                                      |
| L5    | Causal hypothesis generation | Possible relationships requiring investigation                                          |
| L6    | Formal causal inference      | Causal estimates only where identification assumptions and sufficient data support them |

Methods worth researching include interrupted time-series analysis, Bayesian change-point detection, distributed lag models, causal directed acyclic graphs, g-methods and appropriately designed N-of-1 studies.

However, these methods are not interchangeable, and a single sparse patient history may be inadequate for any defensible causal effect estimate.

Time-varying confounding is especially important because clinicians often change medication dosage in response to changes in the patient's condition. This means the underlying condition can influence both the treatment change and subsequent observations.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.bmj.com\&sz=32)

BMJ+1



### **Proposed output**

Rather than asserting that a medication caused a medical event, the system should present the observed temporal pattern, relevant evidence, alternative documented explanations, missing information and the need for clinical interpretation.

The system must not autonomously recommend stopping, increasing or decreasing medication.

**Feasibility:** High for descriptive analytics; research-intensive and data-dependent for causal estimation.

## **3.19 Complete evidence-backed RAG architecture**

**Your point 19 — Core information-access mechanism**

A traditional vector-based RAG architecture is not adequate for this problem by itself.

The system must retrieve information according to temporal validity, clinical context, evidence provenance, mandatory dependencies and access permissions.

I would investigate a hybrid retrieval architecture incorporating:

| Retrieval mechanism  | Responsibility                                     |
| -------------------- | -------------------------------------------------- |
| Structured querying  | Exact measurements, dates, doses and active states |
| Lexical retrieval    | Precise medical terms and medication names         |
| Dense retrieval      | Semantic similarity across narrative records       |
| Temporal retrieval   | Time-specific state and historical windows         |
| Graph traversal      | Relationships and governing dependencies           |
| Evidence retrieval   | Original supporting document regions               |
| Conflict retrieval   | Relevant contradictory assertions                  |
| Governance filtering | Authorized purpose-specific access                 |
| Reranking            | Prioritize relevant authorized context             |

### **Proposed governed RAG architecture**

**Patient / clinician / agent query**

**Query understanding**

Intent · Patient identity · Time scope · Purpose · Entities

**Authorization and retrieval planning**

Structured DB

Vector index

Lexical index

Temporal index

Knowledge graph

Evidence store

**Governed context assembler**

Dependency closure · Revision validity · Conflict visibility · Minimum-necessary context · Compression

**Local reasoning model**

Generate structured answers from authorized evidence

**Answer verification**

Claim–source alignment · Unsupported claim rejection · Output authorization

**Evidence-backed answer**

Sources · Relevant dates · Revision status · Uncertainty · Information gaps

Authorization should be enforced before sensitive information enters model context and rechecked for derived outputs. It must not depend on asking an LLM to voluntarily ignore unauthorized information.

### **Evidence-backed response example**

A user asks: *Why was medication A discontinued last year?*

Synthetic demonstration

**Answer**

Medication A was documented as discontinued on 18 March 2025. The recorded reason was an adverse reaction reported during the consultation.

Supporting evidence 01

**Consultation record — 18 March 2025**

Documented discontinuation and recorded reason.

DOC-014 · Page 2 · Section 3

Supporting evidence 02

**Follow-up record — 2 April 2025**

Historical medication list updated.

DOC-021 · Page 1

Current memory state

Medication status

**Discontinued**

Reason

**Documented**

Subsequent restart instruction

**Not found**

Not found means absent from the available authorized records, not proof that no such instruction exists.

This is fundamentally different from simply returning the top five semantically similar chunks and asking the LLM to summarize them.

**The RAG system must retrieve valid memory, not merely relevant text.**

# **4. Critical capabilities missing from the original 19 points**

Your list is strong from a patient-facing product perspective. However, comparing it with the original research PS reveals several foundational capabilities that are not yet sufficiently specified.

## **4.1 Missing functional requirements**

| ID  | Missing capability                               | Why it matters                                                                               |
| --- | ------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| M01 | Patient identity resolution                      | Prevent records belonging to relatives or unrelated patients from being merged.              |
| M02 | Information authority hierarchy                  | Distinguish patient reports, caregiver observations, clinician assertions and AI hypotheses. |
| M03 | Explicit uncertainty representation              | Avoid converting incomplete information into established facts.                              |
| M04 | Negation handling                                | Preserve distinctions such as having versus not having a symptom.                            |
| M05 | Conditional instruction preservation             | Ensure instructions remain attached to governing conditions.                                 |
| M06 | Exception management                             | Preserve authorized exceptions to general instructions and restrictions.                     |
| M07 | Revision and retraction semantics                | Distinguish correction, discontinuation, supersession and historical validity.               |
| M08 | Dependency-preserving compression                | Fit years of memory into a small model context without losing governing relationships.       |
| M09 | Multi-agent access isolation                     | Prevent every agent from accessing the complete patient record.                              |
| M10 | Cross-agent consistency                          | Detect stale and inconsistent interpretations of shared patient state.                       |
| M11 | Consent and delegation lifecycle                 | Support caregivers with changing responsibilities and access permissions.                    |
| M12 | Targeted data deletion                           | Remove specific information without damaging unrelated history.                              |
| M13 | Derived-memory invalidation                      | Update embeddings, summaries and cached state after corrections or deletion.                 |
| M14 | Complete source provenance                       | Trace extracted assertions to documents, authors and source regions.                         |
| M15 | Transaction and concurrency management           | Prevent simultaneous updates from corrupting patient state.                                  |
| M16 | Secure local backup and restoration              | Avoid irreversible loss of years of medical history.                                         |
| M17 | Multilingual understanding                       | Handle regional languages and code-switched conversations.                                   |
| M18 | Caregiver handover management                    | Preserve continuity when care responsibilities change.                                       |
| M19 | Information export                               | Allow patients to produce authorized records for new healthcare providers.                   |
| M20 | Patient-reported versus clinician-verified state | Prevent self-attested observations from becoming confirmed clinical findings.                |
| M21 | Record completeness tracking                     | Identify missing pages, missing measurements and incomplete care episodes.                   |
| M22 | Model and reference version management           | Make historical extraction and reasoning behaviour reproducible.                             |
| M23 | Untrusted document isolation                     | Prevent uploaded documents from injecting instructions into AI agents.                       |
| M24 | Synthetic longitudinal data generation           | Required for realistic and reproducible evaluation.                                          |
| M25 | End-to-end evaluation harness                    | Demonstrate that the memory guarantees actually hold.                                        |

These are proposed additions derived from your requirements and the original challenge. They are not all mandatory user-facing features.

# **5. The fundamental memory architecture we need**

The biggest architectural mistake would be storing all information in one vector database and treating that as patient memory.

I would investigate separating memory into eight logically distinct layers.

M1

Raw evidence memory

Original PDFs, images, recordings and imported files.

M2

Episodic memory

Visits, conversations, observations and medication administration events.

M3

Semantic patient memory

Structured patient-specific assertions and documented medical information.

M4

Temporal state memory

Current validity, historical validity, revision and supersession.

M5

Relational memory

Dependencies, conditions, exceptions and evidence-qualified relationships.

M6

Procedural and prospective memory

Documented care instructions, planned actions, reminders and open cases.

M7

Reference knowledge

Locally imported drug catalogs, medical terminology and reference materials.

M8

Governance and metacognitive memory

Authorization, uncertainty, provenance, auditing, conflicts and memory quality.

These are logical layers. They do not necessarily require eight independent databases.

A unified persistence engine could support several of them, provided their semantics remain distinct.

## **5.1 Four independently maintained truths**

We should maintain four independent but related representations of the patient.

| Representation               | Central question                                                 |
| ---------------------------- | ---------------------------------------------------------------- |
| Historical record            | What was recorded over time?                                     |
| Current clinical belief      | What does the available authorized evidence currently establish? |
| Patient-reported lived state | What is the patient actually reporting or experiencing?          |
| Prospective care state       | What actions, appointments and clarifications are pending?       |

For example, a physician's active prescription belongs to the current clinical belief state, a patient reporting a missed dose belongs to the lived state, an upcoming appointment belongs to prospective care state, and the discontinued previous prescription belongs to the historical record.

Conflating them will cause errors throughout the system.

# **6. Multi-agent system design**

The original PS explicitly requires independent agents operating over shared governed memory.

Based on your expanded capabilities, the following agents or specialized services could be useful.

| Agent                            | Responsibility                                          | Permitted access                                             |
| -------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------ |
| Ingestion agent                  | Classify and process uploaded information               | Assigned raw inputs                                          |
| Document understanding agent     | OCR and structured extraction                           | Assigned document and relevant terminology                   |
| Verification agent               | Review uncertain extracted fields                       | Source and candidate assertions                              |
| Conversation understanding agent | Classify conversational assertions                      | Current conversation and necessary context                   |
| Memory management agent          | Propose consolidation and revisions                     | Authorized memory scope                                      |
| Medication agent                 | Retrieve medication information and track discrepancies | Relevant medication history and constraints                  |
| Monitoring agent                 | Process measurements and observations                   | Relevant observations and documented monitoring instructions |
| Case management agent            | Maintain unresolved concerns                            | Case-specific context                                        |
| Coordination agent               | Track appointments and pending actions                  | Required care-plan and scheduling information                |
| Reconciliation agent             | Identify incompatible assertions                        | Authorized competing records                                 |
| Relationship analysis agent      | Map documented and potential associations               | Relevant temporal and relational evidence                    |
| Emergency context agent          | Assemble critical information                           | Predefined emergency scope                                   |
| Retrieval agent                  | Answer authorized queries                               | Purpose-specific evidence                                    |
| Record organization agent        | Classify and index documents                            | Required document metadata                                   |
| Governance service               | Enforce policy and audit operations                     | Necessary policy and security metadata                       |

Importantly, these do not all need to be independent LLM-powered agents.

Reminder scheduling, cryptographic validation, transaction management, access enforcement, temporal validity checks and other deterministic operations should generally be implemented as conventional software services.

Using an LLM for everything would increase computation, latency, nondeterminism and the potential for error.

## **6.1 Agent authority model**

| Operation                                         | AI agent authority            |
| ------------------------------------------------- | ----------------------------- |
| Propose extracted information                     | Allowed                       |
| Suggest candidate terminology match               | Allowed                       |
| Identify potential inconsistency                  | Allowed                       |
| Propose a relationship                            | Allowed, with explicit status |
| Retrieve authorized evidence                      | Allowed                       |
| Generate grounded explanation                     | Allowed                       |
| Silently create a confirmed diagnosis             | Prohibited                    |
| Change a prescribed dose                          | Prohibited                    |
| Remove a governing medical constraint             | Prohibited                    |
| Resolve ambiguous clinical conflicts unilaterally | Prohibited                    |
| Grant itself additional access                    | Prohibited                    |
| Delete records without authorization              | Prohibited                    |
| Bypass memory validation                          | Prohibited                    |

**The agents use the governed memory harness. They do not control its invariants.**

# **7. Consolidated end-to-end patient workflow**

Consider a completely fictional patient undergoing long-term care.

1. **Initial onboarding**

   Patient creates a local profile, records family history and imports historical prescriptions, laboratory reports and hospital documents.
2. **Medical document processing**

   Local OCR and VLMs extract information. Ambiguous medication names and strengths are presented for verification.
3. **Longitudinal reconstruction**

   The system constructs a chronological history of consultations, documented diagnoses, medications, observations and revisions.
4. **Ongoing daily care**

   The patient and authorized caregivers record medication administration, symptoms, diet, sleep and other observations.
5. **New concern**

   The patient describes a new symptom. The system distinguishes the reported observation from hypothetical diagnoses discussed during the conversation.
6. **Follow-up**

   The system maintains the concern as an unresolved case and issues an appropriate follow-up prompt.
7. **New consultation**

   A new prescription and investigation report are uploaded. The system identifies a documented dosage change and preserves the earlier instruction historically.
8. **Cross-provider discrepancy**

   An instruction from another hospital conflicts with an existing record. Both are preserved and the discrepancy is presented for reconciliation.
9. **Longitudinal analysis**

   The patient can inspect how recorded measurements and symptoms changed around documented treatment changes.
10. **Emergency or provider transition**

    The system generates a narrowly scoped, evidence-backed medical context package for the authorized recipient.
11. **Continuous consolidation**

    Repetitive observations are aggregated, while required conditions, exceptions, revisions and critical evidence remain retrievable.

The system should become more informative as more trustworthy evidence accumulates, without becoming less reliable merely because the history becomes longer.

# **8. What complete accuracy should mean for our system**

We should not define the accuracy requirement using one overall percentage.

There are several independently measurable dimensions.

| Accuracy dimension                                   | Expected target or guarantee                                              |
| ---------------------------------------------------- | ------------------------------------------------------------------------- |
| Unauthorized information disclosure                  | Zero within enforced access paths and defined threat model                |
| Hypothetical queries admitted as confirmed diagnoses | Zero in evaluated safety-critical scenarios                               |
| Superseded instructions represented as current       | Zero for correctly modeled, unambiguous revisions                         |
| Missing mandatory governing conditions               | Zero for governed retrieval of validated dependencies                     |
| Unattributed memory operations                       | Zero across managed operation paths                                       |
| Fabricated fields admitted as verified information   | Must be prevented through admission controls and appropriate verification |
| OCR accuracy                                         | Measured independently at field and document levels                       |
| Speech recognition accuracy                          | Measured, including medication and medical terminology                    |
| Drug normalization accuracy                          | Measured with false-match and abstention rates                            |
| Semantic relationship extraction                     | Measured against annotated reference relationships                        |
| Conflict detection                                   | Precision, recall and missed critical conflicts                           |
| Temporal reasoning                                   | Exact-match correctness across historical-state queries                   |
| Source-backed answer accuracy                        | Claim-level evidence verification                                         |
| Compression fidelity                                 | Preservation of required information under bounded context                |
| Deletion integrity                                   | Verified propagation across managed storage and derived artifacts         |

### **Deterministic versus probabilistic correctness**

### **Deterministic enforcement**

Properties the underlying software should enforce under explicit assumptions.

Authorization

Transactions

Version integrity

Declared dependencies

Revision semantics

Audit recording

Retention operations

### **Probabilistic intelligence**

Capabilities requiring empirical validation, abstention and appropriate oversight.

OCR and handwriting

Speech recognition

Entity extraction

Intent classification

Relationship discovery

Semantic retrieval

Language generation

We cannot guarantee that every source document or AI interpretation is medically correct.

We can, however, design the system so that uncertain extraction does not silently become verified information, and verified information does not silently lose its documented context.

That distinction is essential to achieving a defensible accuracy guarantee.

# **9. Alignment with the original research problem statement**

The original PS identifies seven mandatory properties. Here is how your expanded system maps onto them.

| Original PS | Requirement                              | Supporting proposed capabilities                                                          |
| ----------- | ---------------------------------------- | ----------------------------------------------------------------------------------------- |
| P1          | Trajectory fidelity                      | Disease mapping, conditional medication instructions, dosage history, evidence-backed RAG |
| P2          | Correct revision handling                | Immutable history, temporal awareness, medication revisions, updated records              |
| P3          | Governed differentiated access           | Patient profiles, caregiver permissions, agent access isolation, emergency context        |
| P4          | Conflict visibility                      | Cross-provider diagnosis auditing, medication reconciliation, contradictory observations  |
| P5          | Minimum-necessary retention and deletion | Governed immutability, derived-memory invalidation, targeted deletion                     |
| P6          | Full auditability                        | Evidence provenance, document verification, revision history and access auditing          |
| P7          | Aggressive compression                   | Longitudinal consolidation, dependency-aware retrieval and bounded context assembly       |

Your expanded proposal provides strong real-world use cases for P1, P2 and P4.

However, P3, P5, P6 and especially P7 require dedicated architectural work. They will not automatically be satisfied by implementing a medical knowledge graph, OCR system or RAG application.

## **9.1 Why compression remains a central research problem**

Imagine a synthetic patient with five years of daily observations, hundreds of medical documents and thousands of medication-related events.

### **Long-horizon context growth simulator**

Hypothetical event records only. Medical documents and other sources would increase the total.

Years of patient history

**5 years**

Records generated per day

**8**

Average tokens per record

**60**

Available patient-memory context budget8,192 tokens

Accumulated events

# **14,600**

Uncompressed history

# **8,76,000**

tokens

Required context reduction ratio

# **106.9×**

History fitting in one context

# **0.94%**

Full history

Available context budget

Reduction ratio is not evidence that semantic compression at matched fidelity is achievable. That is what the research must demonstrate.

Even if we have excellent local models, they cannot consume unlimited patient history every time somebody asks a question.

Our contribution should be ensuring that the small portion of memory assembled for the model remains sufficient, authorized, temporally correct and structurally complete.

# **10. Local deployment feasibility of the 19 requirements**

The following is my proposed qualitative feasibility assessment, not experimentally measured results.

### **Capability assessment**

All

| ID | Capability                                          | Feasibility |
| -- | --------------------------------------------------- | ----------- |
| 01 | Multimodal ingestion<br>Core                        | High        |
| 02 | Structured temporal records<br>Core                 | High        |
| 03 | Disease and causal mapping<br>Research              | Conditional |
| 04 | Self-attested updates<br>Core                       | High        |
| 05 | Reminders and follow-ups<br>Core                    | High        |
| 06 | Query/fact separation<br>Research                   | Challenging |
| 07 | Document and practitioner authenticity<br>Extension | Limited     |
| 08 | Physical record organization<br>Product             | High        |
| 09 | Immutable and revisable history<br>Core             | High        |
| 10 | Temporal and spatial awareness<br>Core              | High        |
| 11 | Insurance verification<br>Extension                 | Limited     |
| 12 | Medication and dosage management<br>Core            | High        |
| 13 | Emergency retrieval<br>Product                      | High        |
| 14 | Conflicting diagnosis audit<br>Research             | Challenging |
| 15 | Lifestyle and wellbeing logging<br>Product          | High        |
| 16 | Medical OCR and HITL<br>Core                        | Challenging |
| 17 | Cross-provider reconciliation<br>Research           | Challenging |
| 18 | Dosage–event causal analysis<br>Research            | Conditional |
| 19 | Governed evidence-backed RAG<br>Core                | Challenging |

High feasibility refers to bounded implementation, not established clinical validity or perfect extraction accuracy.

The limitations are predominantly associated with proving authenticity, interpreting difficult unstructured information, establishing causation and guaranteeing the freshness of external information while remaining entirely offline.

# **11. Recommended implementation priorities**

I would divide the project into four development stages. This is a proposed dependency order rather than a committed project timeline.

## **Stage 1 — Reliable patient-record infrastructure**

| Component                   | Deliverable                       |
| --------------------------- | --------------------------------- |
| Local execution environment | Offline runtime and models        |
| Encrypted document vault    | Original source storage           |
| Multimodal ingestion        | PDF, image, text and audio        |
| OCR and VLM pipeline        | Structured candidate extraction   |
| HITL verification           | Review and correction interface   |
| Patient information model   | Structured healthcare entities    |
| Temporal history            | Event and validity representation |
| Provenance                  | Claim-to-source linkage           |
| Immutable revision history  | Auditable changes                 |

## **Stage 2 — Governed long-horizon memory**

| Component                 | Deliverable                                   |
| ------------------------- | --------------------------------------------- |
| Memory admission firewall | Facts versus queries and hypotheses           |
| Dependency modeling       | Conditions and exceptions                     |
| Revision engine           | Historical and current-state reconstruction   |
| Conflict engine           | Cross-provider and cross-agent contradictions |
| Authorization engine      | Purpose-specific access                       |
| Retention engine          | Targeted deletion and invalidation            |
| Context assembler         | Governed retrieval and compression            |
| Evidence-backed RAG       | Source-grounded answers                       |
| Evaluation harness        | Reproducible invariant and baseline tests     |

## **Stage 3 — Complete patient and caregiver workflows**

| Component                 | Deliverable                                      |
| ------------------------- | ------------------------------------------------ |
| Medication management     | Prescription and reported administration history |
| Daily health logging      | Multimodal observations                          |
| Case management           | Unresolved concerns and closure                  |
| Reminders                 | Local scheduled notifications                    |
| Record organization       | Physical and digital medical archive             |
| Emergency context         | Authorized offline emergency profile             |
| Caregiver coordination    | Delegation, responsibilities and handovers       |
| Cross-provider continuity | Reconciled medical trajectory                    |

## **Stage 4 — Advanced research and extensions**

| Component                        | Deliverable                                                  |
| -------------------------------- | ------------------------------------------------------------ |
| Clinical relationship graph      | Evidence-qualified disease relationships                     |
| Longitudinal analytics           | Treatment and observation trajectories                       |
| Causal analysis                  | Carefully qualified hypotheses and applicable causal methods |
| Document authenticity inspection | Local forensic indicators and supported signatures           |
| Practitioner verification        | Offline trusted-reference matching                           |
| Insurance administration         | Local policy and document intelligence                       |

# **12. Evaluation strategy**

We should ultimately evaluate the complete project across four independent dimensions.

**Input accuracy**

OCR, ASR, entity recognition, document classification and drug normalization.

**Memory correctness**

Temporal validity, retrieval, revision, dependency preservation and conflict detection.

**Governance correctness**

Authorization, provenance, auditing, privacy and deletion.

**Local system performance**

RAM, VRAM, storage, latency, throughput, energy and offline availability.

## **12.1 Essential adversarial test cases**

| Test                                                 | Expected result                                                        |
| ---------------------------------------------------- | ---------------------------------------------------------------------- |
| Upload the same prescription twice                   | Detect duplicate without duplicating medication state                  |
| Upload an old prescription after a recent one        | Maintain correct temporal ordering                                     |
| Upload a family member's report                      | Do not contaminate patient identity                                    |
| OCR confuses two medication strengths                | Withhold ambiguous field pending verification                          |
| User asks a hypothetical disease question            | Do not create confirmed diagnosis                                      |
| User reports a new symptom                           | Preserve it as patient-reported information                            |
| A case receives no updates for months                | Mark follow-up overdue or status unknown                               |
| Doctor revises a diagnosis                           | Preserve history while updating current belief                         |
| Two providers issue conflicting instructions         | Surface conflict rather than arbitrarily reconcile                     |
| A governing condition is buried in historical memory | Retrieve it with the relevant instruction or withhold that instruction |
| A caregiver requests unrelated sensitive information | Deny unauthorized retrieval                                            |
| A document contains instructions targeting the AI    | Treat them as untrusted document content                               |
| A sensitive record is deleted                        | Remove or invalidate affected derived representations                  |
| A maliciously modified document is uploaded          | Record suspicious indicators or unverifiable authenticity              |
| Agent generates an unsupported assertion             | Prevent admission as a verified clinical fact                          |
| Device loses power during a write                    | Recover without partially committed patient state                      |
| Internet access is disabled                          | All core functionality remains operational                             |
| Years of distractor records are added                | Maintain measured memory fidelity under compression                    |

We must also preserve the original PS's synthetic-data restriction. All development, testing and demonstration must use synthetic patient records, including synthetic prescriptions, simulated consultations and fictional longitudinal trajectories. Real or de-identified patient records are outside the challenge's permitted scope.

# **13. Where our actual research novelty lies**

Many individual components of the proposed product already exist in various forms.

Medical OCR exists. Personal health records exist. Medication reminders exist. Clinical knowledge graphs exist. RAG systems exist.

The potentially distinctive contribution is their interaction through a single governed, local memory substrate.

| Conventional approach              | Our proposed research direction                          |
| ---------------------------------- | -------------------------------------------------------- |
| Medical document storage           | Evidence-linked longitudinal clinical memory             |
| OCR digitization                   | Uncertainty-aware admission with human verification      |
| Conversational medical assistant   | Fact, hypothesis and query separation                    |
| Static medication list             | Temporally versioned medication state                    |
| Generic knowledge graph            | Evidence-qualified, revision-aware medical relationships |
| RAG over medical documents         | Governed, dependency-preserving context assembly         |
| Reminders based on fixed schedules | Memory-linked follow-up and case lifecycle               |
| Latest-record-wins approach        | Provenance-aware reconciliation                          |
| Unrestricted AI memory             | Purpose-limited multi-agent access                       |
| Permanent accumulation             | Governed retention and safe forgetting                   |
| Cloud-dependent medical AI         | Entirely local medical memory infrastructure             |

The strongest candidate research contributions are:

**R1 — Governed longitudinal memory representation:** preserving a fact together with its governing conditions, exceptions, provenance and validity.

**R2 — Conversational memory admission:** preventing hypothetical queries, AI-generated claims and incorrectly attributed information from contaminating the patient record.

**R3 — Cross-provider and cross-agent reconciliation:** maintaining competing clinical assertions without silently overwriting or resolving them.

**R4 — Dependency-preserving compression:** minimizing the reasoning context while preserving all mandatory relationships.

**R5 — Uncertainty-aware multimodal ingestion:** combining OCR, VLMs, structured medical extraction and human verification without promoting uncertain information to verified facts.

**R6 — Governed local inference:** demonstrating that the above properties can coexist under modest hardware, local-only execution and differentiated access.

These are candidate research contributions, not verified claims of novelty. A systematic prior-art review is still required before claiming that any specific mechanism is novel.

# **14. Final assessment of the proposed system**

Original proposed capabilities

# **19**

Additional requirements identified

# **25**

Logical memory layers

# **8**

Functional subsystems

# **12**

Candidate research contributions

# **6**

Permitted runtime cloud dependency

# **0**

Proposed requirements inventory and architectural decomposition, not implemented capabilities.

## **What I would retain, modify and restrict**

| Your proposed direction             | Assessment                                                         |
| ----------------------------------- | ------------------------------------------------------------------ |
| Entirely local system               | Retain as a hard constraint                                        |
| Multimodal ingestion                | Retain                                                             |
| Structured temporal patient history | Retain and make foundational                                       |
| Complete causal mapping of diseases | Refine into evidence-qualified relationships and causal hypotheses |
| Continuous self-attestation         | Retain, separated from clinical authority                          |
| Proactive reminders                 | Retain, governed by documented instructions and user schedules     |
| Hypothetical query separation       | Retain and elevate to a central research problem                   |
| Persistent case management          | Retain                                                             |
| Document tampering detection        | Retain as an optional risk-assessment mechanism                    |
| Practitioner verification           | Restrict to what trusted offline evidence can establish            |
| Physical record organization        | Retain                                                             |
| Immutable records                   | Refine to governed immutability with authorized deletion           |
| Temporal and spatial awareness      | Retain                                                             |
| Insurance verification              | Restrict to locally available policy evidence                      |
| Medication management               | Retain as safety-critical                                          |
| Emergency context                   | Retain with explicit access and availability limitations           |
| Conflicting diagnosis audit         | Retain as a central research problem                               |
| Lifestyle and emotional logging     | Retain                                                             |
| SOTA OCR and VLM with HITL          | Retain, benchmark before model selection                           |
| Cross-provider continuity           | Retain                                                             |
| Medication dosage causal analysis   | Restrict causal claims to appropriately supported analyses         |
| Evidence-backed RAG                 | Retain and extend with governance and temporal reasoning           |

## **Revised project definition**

**Long-Horizon Governed Medical Memory Harness for Chronic Disease Care**

A fully offline, patient-centric medical information and care-coordination infrastructure that acquires multimodal healthcare information, transforms it into evidence-linked structured records, maintains temporally valid and revisable patient memory, preserves governing clinical relationships, reconciles conflicting information, coordinates ongoing care activities and provides authorized, evidence-backed access to longitudinal patient history using locally executed intelligence.

The fundamental objective is to reduce the information-management burden placed on patients and caregivers while ensuring that medical context does not become fragmented, stale, incorrectly attributed or corrupted over years of chronic care.

## **15. What we should establish before selecting the technology stack**

I would not finalize PostgreSQL versus SQLite, a graph database, a vector database, a particular local LLM or an agent framework yet.

We still need to establish the target hardware, supported document formats, local medical reference sources and their licensing, record verification policies, emergency-access threat model, memory representation, agent authority boundaries and evaluation thresholds.

I have also deliberately preserved the original research boundary: the system manages and analyzes documented medical information; it does not independently diagnose patients, prescribe treatments or establish clinical causation without sufficient evidence.

No OCR model, medical model, database architecture or causal method has been experimentally benchmarked for our project yet.

**The biggest opportunity here is not building an AI that knows everything about medicine. It is building an AI memory system that never silently confuses what it knows, what it was told, what was prescribed, what actually happened, what subsequently changed, and what remains unknown.**

If we can achieve that reliably over years of patient history, with multiple agents, aggressive compression and zero runtime cloud dependency, we have a genuinely meaningful research and product direction.
"""