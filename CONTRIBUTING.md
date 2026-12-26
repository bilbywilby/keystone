# Contributing

## Guardrails
- Stdlib-only Python (no new runtime dependencies).
- Keep JSON fixtures/resources strict JSON (no comments/BOM).
- Use integer cents for money (`*_cents`); no float money.
- Preserve deterministic outputs and existing contracts/tests.

## Local checks (before commit/push)
```sh
python3 Health/src/fixtures_manifest_tool.py verify --json
sh scripts/verify_manifest_gate.sh
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py" -v
python3 -m unittest test_manifest_and_leak_guard -v
```

If you change tracked gate/manifest artifacts, refresh ledger:
```sh
sh scripts/refresh_manifest.sh
```
