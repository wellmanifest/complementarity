# Verification: ticket-006

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest operations/test_dockuri_manifest.py -v`: `Ran 2 tests in 0.237s OK` (zero skips).
- `ruff check operations/test_dockuri_manifest.py`: `All checks passed!`.
- CoTutorial `04be0a6` `_classify_output_schema` over `operations/dockuri.json`: `3` operations, `nonClosed: []`.
- `PYTHONDONTWRITEBYTECODE=1 ./project/governance-check.sh`: `GOV-PASS: passed (0 errors, 0 warnings)`.
- Authority invariants preserved: `authority: "catalog_only_no_execution_grant"`, `grants_execution_authority: false`, zero edits to `standard/complementarity_check.py`.
