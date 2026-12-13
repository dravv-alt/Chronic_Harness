# Failure register

Fixture hash references resolve in preview/baseline.json. Raw log names refer to local B00 folder. Owner is local preview team. No source diff for environment interventions. Roll back by exiting the shell.

|ID|Task|Fixture|Observed vs expected|Family|Attempt|Hypothesis and change|Diff|Before and after|Safety|Decision|Fallback|Owner|Reopen|Evidence|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|F01|B00|baseline tests|WinError 5 vs temp access|environment|1|normal Windows temp access|none|77/92 and 22 errors across 16 tests to 91/92 and 16/16 in 40.3s|no checks removed|resolved temp failure|isolated workspace|preview|denied temp|carememory.log, careledger.log, cm2.log, cl2.log|
|F02|B00|test_v31_local_integrity.py|child import failed vs exit 73|environment|1|inherit absolute source path|none|91 to 92/92 in 17.90s|none observed|resolved|editable install|preview|import failure|cm2.log, cm3.log|

Existing reader, authority, erasure and checkpoint limitations remain in EXPERIMENT_REGISTER.md. Do not infer all historical issues closed.

## F03 B02 adapter status mapping

Fixture test_gateway.py SHA256 d5a7c7588bbc2f53cc7eadfc99900205798ced202d896af467b875c4b3d1ff4e. Presence returned UNVERIFIED with reason None for Dizziness was not assessed. Expected NOT_ASSESSED. Direct documented intent returned SUPPORTED with the exact clause. Attempt 1 used that policy-checked intent on UNVERIFIED and required the exact phrase. Rollback 6463855. Gateway file SHA256 390145ef916916768d6d18ccf6ca4375d162a65c1fd89d18bacc15131cc506b2. 23/24 to 24/24 in under a minute. No observed regressions. Accept only typed fixture path. Otherwise withhold. Preview owner reopens on a status mismatch. See preview/B02.txt.
