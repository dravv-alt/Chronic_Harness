# Day 4 local preview

Run the authored scenario from the repository root in the existing Python preview environment.

```powershell
$env:PYTHONPATH=(Resolve-Path carememory/src).Path
python -m chronic_preview --day4
```

This uses an in-memory installation with 29 daily records and scripted fixture approvals. Expect 29 observed days, a preceding 28-day median of 1135, one unconfirmed occurrence, one pending goal review and one simulated receipt after two ticks. No prompts, device connection, external input or model required. Reopening the CLI starts fresh.

## Components and checks

| Folder under chronic_preview | Entry point and boundary | Tests under preview_tests |
| --- | --- | --- |
| analytics, workers/analytics | summarize and compare_periods use reviewed observations and half-open local dates. Use analytics_compare_periods in a connected synthetic MCP session with metric, start, middle, stop and zone. | analytics, stdio/test_devices.py |
| baselines, associations, care_packs, workers/monitoring | monitor returns the general pack policy, summary, comparison with personal history and optional paired-day ranks. Associations live only in the returned session record. | monitoring |
| care_plan, medication, workers/care_plan | Plans is the sole plan writer. agenda projects reviewed schedules. Intake stores attributed reports. | care_plan |
| obligations, scheduler, outbox | Obligations.replay accepts valid and recorded cutoffs. Runner.pending lists manual tasks. Runner.tick reconciles and records simulated receipts. | scheduler, recovery |

A documented day may be partial. Steps, energy and recorded sleep intervals are sums. Other supported values are daily sample means. Sleep uses the end date and reported duration. Comparisons weight each observed day equally. Rolling estimates require complete windows. Running deviations reset after missing days. No change classifier or causal inference. The general pack supports only the reviewed measurement schema. Other packs, new data types and real prescriber verification remain disabled.

## Lifecycle and recovery

The trusted host supplies the owner, fixture reviewer and clock. The version binds the complete proposal including explicit schedule times with offsets. A reviewer must confirm that exact version at review and activation. A changed version links to the preceding head. Revoked evidence blocks current use. Historical state reflects recorded transitions and effective dates. Deleting the encrypted proposal prevents reopening its payload. Task, timing, approval and intake metadata remain locally in SQLite. Use only synthetic data.

For a persistent host, reopen the same single-subject MemoryGateway file and construct Vault, Plans and Runner as in scheduler/test_runner.py. Serialize host calls. Explicitly configure preferences and approve each reminder. A manual tick processes due jobs. Timing can change before a claim, independently of the prescription. Quiet hours use local wall time. Frequency uses calendar days and cooldown uses elapsed seconds. Dismissing a reminder leaves the underlying task open. An overdue task has uncertain status until checked in. Attendance and outcome documentation require separate records.

Pending jobs are durable. Each tick reconciles current plans and rechecks authority at receipt time. An interrupted send with a matching receipt reconciles as SIMULATED. An interrupted send without one stays UNKNOWN_EFFECT for manual reconciliation. The host has no automatic background wake, WorkManager, phone alarm or notification delivery. Do not rely on it for time-critical events.
