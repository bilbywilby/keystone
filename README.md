# bilbywilby GitHub workspace

Reusable repository architecture for the bilbywilby GitHub account: profile
README, project index, account-wide community files, per-stack project
templates, and bootstrap/validation tooling.

## Layout

```text
profile/                     GitHub profile README (bilbywilby/bilbywilby)
PROJECT_INDEX.md             Catalog of repositories and their state
docs/
  REPOSITORY_ARCHITECTURE.md Conventions for every repository
  SECURITY_CHECKLIST.md     Pre-release security review
  OBSERVABILITY_BASELINE.md Minimum logging/metrics/alerting baseline
.github/                     Community files to copy into a repository root
templates/
  base/                      Files every repository should have
  python-cli/                Python CLI project template
  kotlin-module/             Kotlin/JVM module template
scripts/
  bootstrap_repo.sh          Render a template into a new project (dry-run by default)
  validate_workspace.py      Validate syntax, placeholders, permissions and secrets
  droid_files.sh             Termux <-> Android ("droid") file toolkit: inventory,
                             hooks audit (HOOK-001), adb pull/push, run-as pull
MANIFEST.sha256              SHA-256 ledger of this workspace (self-excluding)
```

## Usage

```bash
# Create a new project from a template (prints the plan first)
scripts/bootstrap_repo.sh --template python-cli --name my-tool --dry-run

# Execute it once the plan looks right
scripts/bootstrap_repo.sh --template python-cli --name my-tool --execute

# Validate this workspace
python3 scripts/validate_workspace.py

# Verify file integrity
sha256sum -c MANIFEST.sha256
```

All directories are `0700` and files `0600` (`0700` for executable scripts),
matching the convention used across the Keystone projects.
test change
test change
