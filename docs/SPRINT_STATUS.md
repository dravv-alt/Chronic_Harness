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
