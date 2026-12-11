# External benchmark evaluation

The deployable application returns a bounded evidence packet. Its optional model selects evidence IDs and has no free-text answer-generation endpoint. We therefore measured **how often the packet contained the released reference evidence**. None of the figures here is an official end-to-end answer-accuracy or leaderboard score.

## Public release protocols

| Release used | Unit scored and selection | Interpretation |
|---|---|---|
| LongMemEval-S cleaned | Every released question. For answerable items, a success requires at least one returned chunk from **every** reference session. Unanswerable items have a separate empty-packet diagnostic. | Recovering the right session can still miss the answer-bearing turn. An empty packet is a conservative proxy for abstention; the official task judges the generated answer. [Dataset](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) · [Official protocol](https://github.com/xiaowu0162/LongMemEval) |
| LoCoMo | All ten released conversations. In categories 1–4, require every parsed reference turn ID to appear. Skip cases with missing or unresolvable reference sets and category 5 adversarial-answer questions. | This stricter turn-level measure can fail when a good packet contains only one of two necessary turns. Image attachments and derived session summaries are excluded. [Authors’ release](https://github.com/snap-research/locomo) |
| MemoryAgentBench | All questions in the released Accurate Retrieval context labeled `ruler_qa1_197K`. Count whether any reference answer string appears in the packet, case-insensitive with word boundaries. | Lexical answer availability can match incidentally. This is one named context from one capability split. Conflict Resolution, Test-Time Learning and Long-Range Understanding were not scored. [Released data](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench) · [Paper](https://arxiv.org/abs/2507.05257) |

For these general-memory runs each dialogue turn or source document becomes monitoring observation text in a fresh SQLite snapshot. Text exceeding 3,500 characters is split without overlap. The adapter uses role-prefixed text for LongMemEval and speaker-prefixed text for LoCoMo. It runs the actual governed context assembler, with its lexical ranking, role eligibility, scope checks, serialization and 512-token limit. The query field accepts 200 characters; truncations are recorded per trial. All observations share the same application timestamp. Conversation order survives in record identifiers, with no temporal reasoning or clinical edges supplied by the adapter. Gold labels stay outside the snapshot. Snapshot loading bypasses admission, and this experiment does not score ingestion quality. Raw source text stays in an ignored cache.

Results, SHA-256 hashes, and complete per-question metrics are in [summary.json](../careledger/evidence/public-memory/summary.json) and [trials.csv](../careledger/evidence/public-memory/trials.csv). The `hits` column counts recovered gold IDs. The denominator for an exact-evidence success is one question, regardless of its number of gold IDs. Do not average the three benchmarks: they measure different outcomes.

## Healthcare benchmarks and the data boundary

The challenge requires team-generated synthetic patient records. The supplementary-data note in Suggestions.md makes external synthetic patient evaluation conditional on organizer approval. LongMedBench uses real EHR-derived trajectories. We used **team-authored analogues** of documented task families and recorded the following evidence-coverage diagnostics across eight fresh synthetic trajectories, with 256 tokens per query.

| Reference | Actual local exercise | Complete |
|---|---|---:|
| MedMemoryBench | Updated instruction with attached condition; localization before the late correction arrived | 16/16 |
| ESL-Bench | Evidence needed for lookup, a two-measurement trend and a documented device-change explanation | 24/24 |
| LongMedBench | Cross-visit instruction retrieval; joint retrieval of an instruction, condition and visit observation | 8/16 |

The eight joint-retrieval cases all failed. A reviewer can inspect the observation in the workspace, but a governed reviewer query treats instruction heads as eligible top-level candidates. An unrelated observation therefore does not enter that packet. The ESL-style check only requires the input records for a trend or explanation; it does not grade an analytical answer. Some questions reuse the same assertion grammar across seeds and references. The 56 rows are reproducible checks, not 56 independent clinical scenarios. [Local case traces](../careledger/evidence/public-memory/health-analogues.json) · [MedMemoryBench](https://github.com/AQ-MedAI/MedMemoryBench) · [ESL-Bench](https://arxiv.org/abs/2604.02834) · [LongMedBench](https://papers.miccai.org/miccai-2026/0593-Paper4292.html)

The proposed GLM-Bench name refers to the project's own challenge suite. Its existing controls, six-month streaming cases, and multi-year task tests are documented separately. Synthea is a generator. [Internal evaluation](evaluation.md)

## Reproduce

From the repository root, install the project requirements plus PyArrow for the released Parquet file. The public adapter fetches only three explicitly pinned inputs when run with `--fetch`, verifies each digest and reuses them offline thereafter.

```powershell
python -m scripts.public_memory_eval --fetch
python -m scripts.health_protocol_eval
python -m scripts.state_transition_probes
python -m unittest discover -s tests -v
```
