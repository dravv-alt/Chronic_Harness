# Failure register

Fixture hash references resolve in preview/baseline.json. Raw log names refer to local B00 folder. Owner is local preview team. No source diff for environment interventions. Roll back by exiting the shell.

|ID|Task|Fixture|Observed vs expected|Family|Attempt|Hypothesis and change|Diff|Before and after|Safety|Decision|Fallback|Owner|Reopen|Evidence|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|F01|B00|baseline tests|WinError 5 vs temp access|environment|1|normal Windows temp access|none|77/92 and 22 errors across 16 tests to 91/92 and 16/16 in 40.3s|no checks removed|resolved temp failure|isolated workspace|preview|denied temp|carememory.log, careledger.log, cm2.log, cl2.log|
|F02|B00|test_v31_local_integrity.py|child import failed vs exit 73|environment|1|inherit absolute source path|none|91 to 92/92 in 17.90s|none observed|resolved|editable install|preview|import failure|cm2.log, cm3.log|

Existing reader, authority, erasure and checkpoint limitations remain in EXPERIMENT_REGISTER.md. Do not infer all historical issues closed.

## F03 B02 adapter status mapping

Fixture test_gateway.py SHA256 d5a7c7588bbc2f53cc7eadfc99900205798ced202d896af467b875c4b3d1ff4e. Presence returned UNVERIFIED with reason None for Dizziness was not assessed. Expected NOT_ASSESSED. Direct documented intent returned SUPPORTED with the exact clause. Attempt 1 used that policy-checked intent on UNVERIFIED and required the exact phrase. Rollback 6463855. Gateway file SHA256 390145ef916916768d6d18ccf6ca4375d162a65c1fd89d18bacc15131cc506b2. 23/24 to 24/24 in under a minute. No observed regressions. Accept only typed fixture path. Otherwise withhold. Preview owner reopens on a status mismatch. See preview/B02.txt.

## F04 B03 safety defect in preview adapter

Fixture preview_tests/test_workflow.py SHA256 52a72c134610cb8860f638ed783d447c4a1692e7d0b292af0352e29df50942f4. A historical read delivered a synthetic BP after consent expiry. Required zero such disclosures. Quarantined that path immediately. Rollback 6a4b0f5 with sensitive reads disabled. The underlying policy evaluates the supplied timestamp. Attempt 1 required current authorization for every previously applicable consent before and after the historical read and before delivery. Conservatively block the whole run on lapse, even if a newer grant exists. Adapter SHA256 6d9f2bd3fed93f21e31f9258b2ecb482b48e0b9c3f104a4d64e16518157288d5. Within two minutes 32/33 became 33/33, then 36/36 including adversarial replacement and mid-run revocation tests. Local b03-first.txt and preview/B03.txt. No observed regressions. Preview owner reopens on any unauthorized output. No production authorization claim.

## F05 B04 hardware verification gap

See preview/B04.txt for trace hash and preflight. No exact device/runtime supplied to the session. Expected 24 paired generations plus tool and resource probes. Zero executed. Attempt 0, no failing intervention or diff. No safety exposure. Preview owner keeps model disabled until exact hardware and model identity are available. Do not substitute desktop inference.

## F06 B07 Gallery verification gap

No paired Android device or verified Gallery runtime in B04. Attempt zero, no changed device configuration. Endpoint permission and TLS compatibility UNKNOWN. Desktop loopback only. No LAN, remote HTTPS, device or sync claims. Preview owner reopens with authenticated compatible test hardware. Evidence in preview/B04.txt and preview/B07.txt.

## F07 B08 confirmed stale run completion

Rollback 6882e99. Fixture demo_request, equivalent visit.json SHA256 bbe8ebe21351ea41225131ad456f8d69a85f78acc30485565bf9263ea9ec4aca. Reentrant cancellation during first read returned CANCELLED then old PARTIAL and stored PARTIAL. Expected cancellation to remain terminal. Immediate quarantine of overlapping delivery. Attempt 1 bound journal writes to newest attempt inside a transaction. Same reproduction returned CANCELLED then old BLOCKED and stored CANCELLED. One stale delivery to zero. Run store SHA256 bce43e3c109bfeba74b42d6ca188a888f8c727ad658a47e6207400a8c3c6d8f8. Under two minutes for intervention. No observed safety regression on scoped recovery checks. Preview owner reopens on stale completion. Disable overlapping workflows on recurrence. See preview_tests/recovery/test_runs.py and preview/B08.txt.

## Environment notes for B06

The secondary package index failed DNS lookup. Reducing retries allowed installation from PyPI into .runtime/preview-sdk. Pip warned about unrelated installed packages, so the target stays separate from legacy environments. Restricted subprocess probe did not complete and was stopped. Normal Windows execution verified the same SDK tests. No production changes to accommodate sandbox behavior.

## F08 B12 Android environment and hardware verification gap

Correction to B00. LOCALAPPDATA was redirected in the sandbox. Android Studio's jdk.table.xml pointed to the real profile under AppData/Local/Android/Sdk. Found platform 34, adb and build-tools, zero connected test devices. No platform 36 or on-disk emulator profile confirmed. Official Health Connect 1.1.0 metadata requires compile SDK 36 and Android Gradle plugin >=8.9.1. Approximately 0.9 GB free. No full build started. No change to the machine SDK. One environment lookup correction, zero failed hardware interventions. Both Kotlin files compiled against extracted class files only. Preview owner reopens with adequate build environment and synthetic device. No native delivery claim. See preview/B12.txt.

## F09 B12 iOS and sync verification gap

Windows has no available Swift/Xcode toolchain or paired iOS target. Zero device attempts. iOS library and host source uncompiled. Network mode remains disabled pending real authenticated pairing, key custody and device verification. In-process fixture channel and explicit test JSON review only. Preview owner reopens with macOS signing and isolated hardware. See connectors/README.md.

## F10 B16 native scheduling verification gap

Fixture 14bef61c201fd64ee720993eeed55ad20b2c6964 (Git blob of preview_tests/scheduler/test_runner.py). Zero native attempts. F08 and F09 remain open. No Android WorkManager, alarm permission, reboot or iOS notification evidence. Preview team retains the manual pending list and local receipt simulation. Reopen with a compatible build and isolated test device. No live effects authorized. See preview/B16.txt.

B13 evidence formatting check found CRLF in the captured console log. Normalized the text to LF and reran the Git whitespace gate before commit edd9ef4. No numerical or safety gate failed.
