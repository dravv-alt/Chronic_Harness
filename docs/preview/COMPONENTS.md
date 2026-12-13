# Debugging the synthetic desktop preview

All paths below are relative to chronic_preview/. Legacy CareMemory and Care Ledger remain in their original locations. Start from the project root in PowerShell. The SDK directory is isolated and ignored. Use a separate shell for legacy tests to keep their original dependency versions.

```powershell
# Only on a machine missing the SDK target, with the existing B00 Python dependencies
python -m pip install --only-binary=:all: --target .runtime/preview-sdk -r chronic_preview/mcp_server/requirements.txt

# For this shell
$env:PYTHONPATH=(Resolve-Path .runtime/preview-sdk).Path+';'+(Resolve-Path carememory/src).Path
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m chronic_preview
python -m pytest preview_tests -q -p no:cacheprovider
```

Use the test path in place of preview_tests to isolate a component.

| Folder | Responsibility | Test under preview_tests/ |
|---|---|---|
| contracts | Wire types and trusted installation identity | test_contracts.py |
| demo | Embedded synthetic sources and owner | test_workflow.py |
| gateway | Scope and fresh permission checks | test_gateway.py, test_delivery.py |
| verification | Exact field, unit, time and quote checks | test_workflow.py |
| workflow | Fixed clinic stages, partial result and reauthorization | test_workflow.py |
| cli | Desktop process and local run database | test_workflow.py |
| desktop | Tk rendering of the same brief | test_workflow.py covers text only |
| registry | Six validated reads, request budget and replay | registry/ |
| mcp_server | Shared SDK handlers and serialized SQLite worker | stdio/ |
| stdio | Process transport | stdio/ |
| loopback | Temporary IPv4 Streamable HTTP probe | loopback/ |
| run_store | Run metadata and cancellation fencing | recovery/test_runs.py |
| outbox | Simulated effect and local receipt recovery | recovery/test_effects.py |

Use `python -m chronic_preview.stdio` only from a trusted MCP client with the above environment. It waits for JSON-RPC on stdin. The automated client is in preview_tests/stdio/test_sdk.py. For memory_get_visit_field send `{"schema_version":"1","idempotency_key":"request1","field":"blood_pressure"}`. The selected visit and authorization are fixed by launch. No remote MCP server discovery. The local session has at most 256 distinct keys and reads recheck permissions. A denied launch advertises no tools. The SDK warning about a tool missing from the list during the denial test comes from the SDK client. The server still denies that call.

The desktop brief and tools share VisitReader, retrieval, verification and rendering. The desktop runs the coordinated workflow directly. The transport registry exposes documented data only and leaves out the patient report. There is no effect tool. The loopback test creates and closes its own ephemeral server. Do not expose this synthetic probe on a network.

The CLI uses LOCALAPPDATA/ChronicPreview/synthetic.sqlite for run metadata. A new attempt fences earlier writers. On retry the caller resubmits the same payload and the workflow rechecks the evidence. Inspect attempts.step, attempts.error and transitions for failures. Evidence identifiers in attempts.refs are hashed, not anonymized. No brief cache. The separate simulation tests use their own databases. An uncertain send without a receipt requires manual reconciliation and never triggers a blind retry. No real scheduling or sharing.

This checkout depends on uncommitted legacy source files from B00. Fresh-clone reproducibility, release licensing and full offline validation are pending.
