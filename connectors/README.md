# Local synthetic health connector tests

Use isolated synthetic profiles only. The native companions are experimental source projects. No live vendor, real patient, APK, signed iOS build, wireless sync or clinical use is verified. The test channel cannot pair phones. Android and iOS independently read their OS stores. MCP exposes reviewed fixture records on the desktop. It has no permission to operate a phone or approve imports.

## What works in this checkout

From the repository root in PowerShell with the existing B00 environment and Day 2 SDK target

```powershell
$env:PYTHONPATH=(Resolve-Path .runtime/preview-sdk).Path+';'+(Resolve-Path carememory/src).Path
python -m chronic_preview --connections
python -m chronic_preview --connections --ui
python -m chronic_preview.device_review android synthetic.samsung steps connectors/examples/android-steps.json
python -m chronic_preview.device_review ios synthetic.apple steps connectors/examples/ios-steps.json
python -m pytest preview_tests/devices preview_tests/stdio/test_devices.py -q
```

Review asks for SYNTHETIC before reading, shows the normalized values, units, timestamps, source and fingerprint, then requires APPROVE. The vault is in memory for this command and closes on exit. The Tk screen is a three-fixture demonstration. It does not enumerate attached hardware. Manual and CSV fallback APIs live in chronic_preview/ingestion and csv_import. See preview_tests/ingestion for the exact schema. PDF support is limited to an authored single-line fixture using pypdf 5.3.0.

A local SDK client can launch `python -m chronic_preview.stdio --device-fixture samsung` (or google or apple). Six standard reads plus device_get_sync_status, device_read_measurements and analytics_compare_periods are then available. Call the first two device tools with a distinct idempotency key, for example `{"schema_version":"1","idempotency_key":"read1"}`. For adjacent calendar windows call analytics_compare_periods with `{"schema_version":"1","idempotency_key":"period","metric":"steps","start":"2025-01-01","middle":"2025-01-02","stop":"2025-01-03","zone":"UTC"}`. The second day has no sample, so the difference is unknown. The fixture server creates a new isolated store. It cannot read a prior CLI review. All fixture approvals are scripted for embedded synthetic records only. No arbitrary file, user identity, permissions or device name accepted in tool arguments.

## Platform matrix

| Platform | Proposed foreground path | Limits and evidence |
|---|---|---|
| Android | [Health Connect availability](https://developer.android.com/health-and-fitness/health-connect/availability) and [permission flow](https://developer.android.com/health-and-fitness/health-connect/get-started) | Android 9+ with Play services and an available provider, no work profile. Built in from Android 14. Earlier supported phones need the Health Connect app. Kotlin compilation only. |
| Samsung Health and Galaxy Watch | [Samsung Health sharing](https://developer.samsung.com/health/health-connect-faq.html) on the phone | Source app must have shared the selected measurement. No watch pairing or partner SDK. |
| Google Health and Fitbit | [Google Health supported directions](https://support.google.com/googlehealth/answer/14506680?hl=en-GA) | Read and write categories differ. Do not infer availability from a dashboard. [Google Fit](https://support.google.com/fit/answer/12830119?hl=EN) only if it writes to Health Connect. |
| Apple Health and Watch | [HealthKit](https://developer.apple.com/documentation/xcode/configuring-healthkit-access) on iPhone | User must allow reads for each type. [Empty reads may hide a denial](https://developer.apple.com/documentation/healthkit/hkauthorizationstatus). Source only. |
| Other apps | OS store if authorized, otherwise reviewed synthetic CSV or manual entry | Direct BLE, proprietary protocols and vendor clouds disabled. |

## Native test builds and manual handoff

Android project in android/. Open as a standalone Gradle project with JDK 17, Gradle 8.11.1 and compile SDK 36. The declared AndroidX Health Connect 1.1.0 AAR requires compile SDK 36. Use a debug build on an isolated test phone. Grant only the selected metric. Select a period with one source in the last 24 hours. The preview will refuse mixed origins and more than 500 records. Save the reviewed batch. The export is private to the app. For a debug test phone, transfer over an authorized local USB debug session using `adb exec-out run-as org.chronic.preview cat files/samples.json` with binary-safe stdout capture to an unsynced local test file. Do not use shared cloud storage. Clear the private export after testing.

iOS project in ios/. Package.swift defines the reader library. On macOS generate the companion project with XcodeGen from project.yml, set an appropriate signing team, confirm the HealthKit entitlement and read usage text, then run on a synthetic test profile. To inspect a saved test batch use the local development app container's Documents/samples.json. Delete the private export after testing. No Apple developer account, signing or deployment was used here.

Review the exported JSON using the matching device_review command above with the exact package or bundle identifier, selected metric and local filename. The companion read and desktop import are separate manual actions. This file is plaintext. Device_sync.LocalChannel only authenticates the in-process synthetic envelope after the desktop has read the file. Its key is ephemeral. It provides no file encryption or device authentication. Production sync remains disabled.

## Scope

Both native readers target steps, weight, pulse, nutrition energy and sleep intervals. Android sleep is session length and iOS sleep is in-bed duration. Neither is time asleep. Meals are energy samples only. No automatic daily totals or medical interpretation. Times are normalized to whole UTC seconds, with original source JSON retained per sample inside the vault. Subsecond collisions and revisions need further review. Apple recorded time is the query cutoff, not a measurement creation date. An identical record ID with changed content requires reconciliation. Native incremental update/deletion tokens, persistent queues, cross-device revocation and full vendor sync are pending. Source withdrawal in the desktop fixture is an explicit owner action. Missing permission never implies deletion. Vendor applications may independently depend on their own cloud services.
