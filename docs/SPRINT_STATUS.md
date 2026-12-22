# Local research preview

## 2026-12-13 B00 verified

Started main 6f549f2dbc4986e0a74b9a59a12fe84600f432dc, 12 ahead of locally cached origin/main. No staged changes. 14 modified (+559/-39), 226 untracked. SHA-256 verified all 692 tracked/nonignored files after tests. Extra generated fixture hashes in preview/baseline.json. Local B00 archive dirty.zip holds 240 verified originals, diff.patch and raw logs adjacent outside OneDrive. Preserve these before cleanup. Source at HEAD alone lacks visit_fields and current gateway changes. No legacy files staged. Local branch codex/local-preview.

From root in PowerShell with normal temp permissions

```powershell
$env:PYTHONPATH=(Resolve-Path carememory/src).Path
Push-Location carememory
python -m pytest -v
Pop-Location
# Fresh shell from root
Push-Location careledger
python -m unittest discover -s tests -v
Pop-Location
```

92/92 in 17.90s including visit, deletion, restart and synthetic end-to-end tests. Ledger 16/16 in 12.867s. See preview/cm3.txt and cl2.txt. No model, real records or benchmark campaign. About 1 GB disk free at freeze. HF snapshot root weight hashes only. No Android device verified. B01 next. B01–B26 pending. R00–R14 locked until integration and release gates. No publication.

- H01 NOT_STARTED
- H02 NOT_STARTED
- H03 NOT_STARTED
- H04 NOT_STARTED
- H05 NOT_STARTED
- H06 NOT_STARTED
- H07 NOT_STARTED
- H08 NOT_STARTED
- H09 NOT_STARTED
- H10 NOT_STARTED
- H11 NOT_STARTED
- H12 NOT_STARTED
- H13 NOT_STARTED
- H14 NOT_STARTED
- H15 NOT_STARTED
- H16 NOT_STARTED
- H17 NOT_STARTED
- H18 NOT_STARTED
- H19 NOT_STARTED
- H20 NOT_STARTED
- H21 NOT_STARTED
- H22 NOT_STARTED

## 2026-12-13 B01 contracts

15/15 fixture checks. Rollback 2e2920c. Trusted local process binds the demo patient. No login, privileged UI or device import enabled. Contract-only types for later tasks confer no authority. B02 next.

PowerShell from root with B00 PYTHONPATH set, run `python -m pytest preview_tests -q -p no:cacheprovider`. Evidence in preview/B01.txt. No release.

## 2026-12-13 B02 fixture gateway

H07 and H08 FIXTURE_VERIFIED for scoped fields only. 24 checks including the B01 suite. Current host grant checked around gateway reads. Positive insufficient budgets and denied evidence can both yield UNVERIFIED. No raw packet or free-form text is released. Flat means closure disabled in diagnostic assemble only. B03 next.

PowerShell from root with B00 PYTHONPATH set, run `python -m pytest preview_tests -q -p no:cacheprovider`. Evidence in preview/B02.txt. No release.

## 2026-12-13 B03 synthetic visit preparation

H16 FIXTURE_VERIFIED for the single-process brief only. H19 FIXTURE_VERIFIED on the scoped cases including F04. B08 recovery and B23 safety campaign still required. Release blocked. No reader, no model tokens, no effects, no external tools. From root in PowerShell

```powershell
$env:PYTHONPATH=(Resolve-Path carememory/src).Path
python -m pytest preview_tests -q -p no:cacheprovider -s
python -m chronic_preview
python -m chronic_preview --ui
```

36/36 passed. CLI executed with LOCALAPPDATA pointed at the local B00 evidence directory. Normally only hashes and step names persist under LOCALAPPDATA/ChronicPreview/synthetic.sqlite. UI uses the same run_demo and display functions. Native window interaction unverified. Embedded synthetic records reload each launch. No custom patient inputs. Restart from a serialized interrupted checkpoint re-reads all evidence. No cached brief. No multi-process fencing. Approval, sharing and device operations unavailable.

Matched direct and coordinated results on one request, one exact BP and three unresolved fields. Both used 1024 nominal regex units per retrieval batch split across four fields. Direct one batch, coordinated two including revalidation. This means 4 vs 8 field reads underneath, not eight model tool calls. No generative model or repair. Single-run timing in preview/B03.txt includes coordination and revalidation, excludes fixture setup. No performance advantage inferred. Conflict and late addendum exercised separately. Positive tight budgets may return UNVERIFIED. Reports are attributed only. CLI output below.

```
PARTIAL
Patient report  I felt dizzy.
BP: 118/76 mmHg [v1/bp1, 2025-01-02T00:00:00Z]
Arrival time, pulse and dizziness documentation  NO_RECORD
```

## 2026-12-13 Day 1 checkpoint

B00 2e2920c, B01 6463855, B02 6a4b0f5, B03 d91fd46. Final unchanged B00 commands passed CareMemory 92/92 and Ledger 16/16. See preview/B03.txt. Rechecked 695/695 file hashes including three ignored generated fixtures. Original uncommitted inputs remain on disk. No advanced research or release. B04 BLOCKED on F05, attempt zero. H20 model path disabled. Verified prompt preparation only with python scripts/preview_edge_inputs.py, see preview/B04.txt. No device claims.

Next checkpoint starts B05 typed registry, then B06 SDK stdio, B07 compatibility and B08 durable recovery. No mcp module detected by Python 3.12.6 at inspection. Verify space before dependency changes. B05–B26 NOT_STARTED. All H rows retain initial state unless superseded above. No public release, pairing, autonomous actions, real records or clinical use.

## Day 2 early start, 2026-12-13

See preview/DAY2.md. Component packaging preserved the original import paths. B00 PYTHONPATH and python -m pytest preview_tests -q -p no:cacheprovider passed 36/36 in 1.80s. python -m chronic_preview returned the same partial brief with BP 118/76 and three gaps.

## B05 Register six scoped read tools

Fixture verified. Reuse VisitReader and independent verification. Two bounded retrieval batches per read. No writes, unstructured search or model privileges. Idempotency bound to one process and capped at 256 distinct keys. No record cache. B06 next. See preview/B05.txt for commands and results. 49 passed in 1.17s

## B06 Serve governed tools over pinned MCP stdio

H17 actual synthetic stdio verified with MCP 1.30.0, protocol 2025-11-25. SDK negotiation returns a supported version for an unsupported proposal. Typed errors are application results. Cancellation and timeout verified at worker boundary, not forced termination of SQLite reads. Worker finishes in-flight work without returning it to a cancelled caller. Startup via python -m chronic_preview.stdio with PYTHONPATH in evidence. Install python -m pip install --target .runtime/preview-sdk -r chronic_preview/mcp_server/requirements.txt alongside B00 environment. B07 next. See preview/B06.txt for commands and results. 55 passed in 11.61s

## B07 Verify temporary loopback MCP with bounded launch access

Real temporary IPv4 loopback, synthetic data only. Post-only stateless probe, version header required even for initialize. Tests use HTTP client with proxies disabled. Ephemeral bearer checked at request entry. 60 second expiry, 24 requests, 8192 byte body cap. No persistent service, LAN, paired client or Gallery verification. F06 remains open. B08 next. See preview/B07.txt for commands and results. 56 passed in 10.62s

## B08 Fence run attempts and reconcile local simulated receipts

H16 fixture recovery verified. The clinic workflow uses run_store. CLI replay against the Day 1 database preserved the same cited PARTIAL brief. Independent outbox harness uses a trusted synthetic authority callback, not a real plan writer or a callable MCP effect. No real notifications. Test-only approval digest binds fields, not authentication. Uncertain sends remain UNKNOWN_EFFECT without automatic retry. Four abrupt exits, actual SQLite page limit, clock shifts, cancellation, access withdrawal and stale lease checked. No exactly-once, power-loss, separate device or production authority claim. F07 regression passed. B09 next. See preview/B08.txt for commands and results. 75 passed in 22.95s

## Day 2 checkpoint, 2026-12-13

Local branch codex/local-preview. Folder separation 38b1436, B05 96d3870, B06 2ef7174, B07 6882e99, B08 2dac128. [Component guide](preview/COMPONENTS.md). Latest preview suite 75/75, CareMemory 92/92 in 21.19s and Care Ledger 16/16 in 23.742s via B00 commands in separate environment. See [regression evidence](preview/day2-regression.txt). 695/695 frozen digests unchanged. Original 240 paths remain dirty. No legacy changes staged. No push or release.

H17 REAL_VERIFIED for the local synthetic stdio boundary only. Loopback smoke passed. Gallery F06 and phone F05 blocked at attempt zero. H16 FIXTURE_VERIFIED. H19 and H22 partial fixture coverage only pending B12 and B23. No external effects, full device, authenticated pairing, offline campaign, encryption or clinical claims. F07 resolved in tested scope. B09 storage and normalization next, then B10–B12. R00–R14 remain locked.

## H16 Connect intake, visit and independent validation workers

Day 3 prerequisite after 756df02. CLI and MCP now execute the same deterministic in-process Team. One ordered, immutable task per role. Field capabilities expire at return. The deadline is cooperative. Journal traces for clinic runs contain worker role, purpose, budget and outcome only. No model, OS sandbox, monitoring, medication or analytics agent claimed. B09 next. See preview/H16.txt for commands and results. 77 passed in 20.50s

## B09 Store reviewed synthetic measurements through CareMemory

H03/H05 scoped fixture checks. Canonical event and source bytes in authenticated payload. Placeholder FTS text only for these measurements. SQLite metadata, WAL and key sidecars do not meet production protection requirements. No backup restoration interface, trusted anchor custody or real records. Replayed old sidecar after deletion, corrupted payload, restart, historical correction, rollback and existing audit checks. B10 next. See preview/B09.txt for commands and results. 40 passed in 3.39s

## B10 Require review for synthetic form, CSV and digital PDF imports

H02 scoped. Manual input, strict CSV and opt-in single-row synthetic PDF with pypdf 5.3.0. Raw bytes per record and explicit review fingerprint retained in process pending approval. Only measurement candidates, never prescriptions. No general document parser, OCR, ASR, clinical PDF or untrusted uploads. B11 next. See preview/B10.txt for commands and results. 11 passed in 1.37s

## B11 Reconcile source revisions and cursor commits

H04 synthetic source batches. Atomic receipt and checkpoint, duplicate replays, gap refusal requiring backfill, explicit owner-confirmed source withdrawal and overlap ambiguity. Retry interrupted withdrawal to finish shredding. No OS change-token service or automatic deletion on missing permission. B12 next. See preview/B11.txt for commands and results. 13 passed in 1.43s

## B12 and Day 3 checkpoint 2026-12-13

Worker runtime fe09119, vault 5d0691a, import 329cd21, reconciliation b339d21. H01 FIXTURE_VERIFIED. H22 partial only. See [connector guide](../connectors/README.md) and [B12 evidence](preview/B12.txt). B00 regression commands in a separate shell, 92/92 CareMemory and 16/16 Care Ledger. Preview 101/101, including actual MCP subprocess reads against synthetic Samsung, Google and Apple inputs. CLI connections and Android fixture manual approval executed. Native UI, live devices, APK, iOS build, automatic phone-to-PC sync, platform change tokens and backup custody unverified. Kotlin class compilation only. F08 corrects the earlier SDK lookup. F09 iOS blocked. Local session imports and read-only fixture tools are separate. No production release. 695 frozen hashes unchanged. No changes to legacy owners or research outputs.

Next B13 deterministic analytics, then B14–B16. Monitoring, plan, medication and scheduler workers depend on those capabilities. No advanced experiments.

## B13 Add coverage-aware SQL summaries and read-only period comparisons

H09 fixture verified. Use analytics_compare_periods with --connections, adjacent half-open dates and an IANA zone. Daily totals count documented samples only. Ambiguous intervals and gaps suppress comparisons. Sleep variability uses local start minutes from noon. Signed CUSUM and EWMA are descriptive. Medication and association calculators await B14 and B15 inputs. No new failures. [Checks](preview/B13.txt)

## B14 Add personal baselines and exploratory paired-day monitoring

H10 and H11 fixture verified. monitor returns session-scoped associations with paired n and possible days. Default history uses 28 previous days and 75% coverage. Lag pairs earlier x with later y, at least ten pairs. Uncertainty remains unquantified. General pack only, no diagnostic labels, alarms or disease agents. Unsupported metrics and clinical packs stay disabled. No new failures. [Checks](preview/B14.txt)

## B15 Bind reviewed synthetic plan revisions to schedules and intake history

H06, H12 and H13 fixture checks passed. Plans uses the CareMemory gateway for encrypted proposals, with transitions in the same transaction. Care Ledger remains a reference for revisions and attributed events. Host-only fixture_prescriber review and activation require an exact version and current reviewed evidence. No real credential verification or device authorization. PRN has no generated times. Intake.counts describes due documentation. Plan erasure removes access to its payload. Local transition and self-report metadata persist. No new failures. [Checks](preview/B15.txt)

## B16 Reconcile persistent obligations and fence simulated reminders at dispatch

H14 manual fallback. [Day 4 guide](preview/DAY4.md). Attributed replay, separate appointment outcomes, quiet hours, preferences, deduplication and crash reconciliation verified on fixtures. SQLite rows require fingerprint field comparison in the existing outbox. F10 tracks unavailable native scheduling. No background delivery. Day 4 checkpoint at B16. B13 edd9ef4, B14 88fb237, B15 b9a1446. All 227 pre-existing local files unchanged. 694 of 695 B00 hashes match. README already changed at 19b7cf5. No advanced research. [Checks](preview/B16.txt)
