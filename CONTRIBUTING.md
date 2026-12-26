# Contributing

Thanks for helping improve Keystone Health.

## Safety rules (required)
- **No PHI** in issues, commits, fixtures, logs, or screenshots (no SSNs, full DOBs, member IDs, addresses, phone/email).
- **No secrets** (tokens/keys/passwords).
- Keep changes **stdlib-only** (no new dependencies).
- Money is **integer cents** only (`*_cents`); no float money.
- JSON fixtures/resources must be strict JSON (no BOM, no duplicate keys, no comments).

## Before opening a PR / pushing
Run:
```sh
PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
```

If you changed guarded files/manifests, refresh locally:
```sh
sh scripts/refresh_manifest.sh
```

## Good contributions
- Schema-valid real-world fixtures (de-identified) + tests + golden-matrix updates
- Plain-language docs for Peepaw/Meemaw
- Fail-closed validation/gate hardening
- Deterministic, auditable reports

## Commit style
- Small, focused commits
- Include evidence (tests/gate output summary)
