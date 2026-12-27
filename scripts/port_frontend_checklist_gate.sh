#!/usr/bin/env bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C

# Portable port of Keystone frontend checklist gate to sibling repos.
# Termux: SRC_REPO defaults to $HOME/repos/keystone
# AntiGem/Linux: set SRC_REPO explicitly if needed.
SRC_REPO="${SRC_REPO:-$HOME/repos/keystone}"
if [ ! -d "$SRC_REPO/docs" ] && [ -d "$(pwd)/docs" ]; then
  SRC_REPO="$(pwd)"
fi
TARGET_BASES=("$HOME/repos" "$HOME/projects" "$HOME/pa_health_repos" "$HOME")
TARGET_NAMES=("keystone-sync" "tech-ref-portal" "PA_Health_Folded_2026")
APPLY="${APPLY:-0}"
STAGE_ROOT="${TMPDIR:-/tmp}/fe_gate_stage.$$"
LOCK_FILE="${TMPDIR:-/tmp}/port_fe_gate.lock"

cleanup() { rm -rf "$STAGE_ROOT"; }
trap cleanup EXIT
mkdir -p "$STAGE_ROOT"
exec 9>"$LOCK_FILE"
flock -n 9 2>/dev/null || { echo "WARN: flock unavailable or lock held: $LOCK_FILE" >&2; }

refuse_symlink_path() {
  local p="$1"
  if [ -L "$p" ]; then echo "ERR: symlink refused: $p" >&2; exit 1; fi
}

atomic_write_file() {
  local dest="$1" mode="$2" content_file="$3"
  local parent tmp
  parent="$(dirname "$dest")"
  mkdir -p "$parent"; chmod 0700 "$parent"
  refuse_symlink_path "$parent"; refuse_symlink_path "$dest"
  tmp="$(mktemp "$parent/.tmp.XXXXXX")"
  cat "$content_file" > "$tmp"
  chmod "$mode" "$tmp"
  mv -f "$tmp" "$dest"
}

resolve_repo() {
  local name="$1" base cand
  for base in "${TARGET_BASES[@]}"; do
    cand="$base/$name"
    if [ -d "$cand/.git" ]; then printf '%s\n' "$cand"; return 0; fi
  done
  return 1
}

for req in docs/frontend_checklist_gate.json scripts/check_frontend_checklist_gate.py tests/test_frontend_checklist_gate.py config/checklist_gates.json config/waivers.json scripts/audit_frontend_gates.py; do
  [ -f "$SRC_REPO/$req" ] || { echo "ERR: missing source $req in $SRC_REPO" >&2; exit 1; }
done

cat << 'PYEOF' > "$STAGE_ROOT/patch_workflow.py"
import sys
from pathlib import Path
wf_path = Path(sys.argv[1])
step_block = """      - name: Check pinned Front-End Checklist gate
        run: |
          python3 scripts/check_frontend_checklist_gate.py --gate docs/frontend_checklist_gate.json --waivers config/waivers.json
"""
marker = "check_frontend_checklist_gate.py"
if not wf_path.exists():
    wf_path.parent.mkdir(parents=True, exist_ok=True)
    wf_path.write_text("""name: frontend-checklist-gate
on:
  pull_request:
  push:
    branches: [main, master]
permissions:
  contents: read
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.x'
""" + step_block, encoding="utf-8")
    print(f"CREATED_WF {wf_path}")
    raise SystemExit(0)
raw = wf_path.read_text(encoding="utf-8")
if marker in raw:
    print(f"SKIP_WF_EXISTS {wf_path}")
    raise SystemExit(0)
lines = raw.splitlines(keepends=True)
out=[]; inserted=False
for line in lines:
    if not inserted and "run: python3 -m unittest" in line:
        out.append(step_block); out.append(line); inserted=True
    else:
        out.append(line)
if not inserted:
    if out and not out[-1].endswith("\n"): out[-1] += "\n"
    out.append(step_block)
wf_path.write_text("".join(out), encoding="utf-8")
print(f"PATCHED_WF {wf_path}")
PYEOF

found=0
for name in "${TARGET_NAMES[@]}"; do
  repo="$(resolve_repo "$name" || true)"
  if [ -z "$repo" ]; then echo "MISSING_REPO $name"; continue; fi
  found=$((found + 1))
  echo "TARGET_REPO $name -> $repo"
  if [ "$APPLY" != "1" ]; then echo "  DRY_RUN (set APPLY=1)"; continue; fi
  atomic_write_file "$repo/docs/frontend_checklist_gate.json" "0600" "$SRC_REPO/docs/frontend_checklist_gate.json"
  atomic_write_file "$repo/config/checklist_gates.json" "0600" "$SRC_REPO/config/checklist_gates.json"
  atomic_write_file "$repo/config/waivers.json" "0600" "$SRC_REPO/config/waivers.json"
  atomic_write_file "$repo/scripts/check_frontend_checklist_gate.py" "0700" "$SRC_REPO/scripts/check_frontend_checklist_gate.py"
  atomic_write_file "$repo/scripts/audit_frontend_gates.py" "0700" "$SRC_REPO/scripts/audit_frontend_gates.py"
  atomic_write_file "$repo/tests/test_frontend_checklist_gate.py" "0600" "$SRC_REPO/tests/test_frontend_checklist_gate.py"
  wf_target="$repo/.github/workflows/frontend-checklist-gate.yml"
  for cand in "$repo/.github/workflows/hosted-ui-smoke.yml" "$repo/.github/workflows/ci.yml"; do
    [ -f "$cand" ] && wf_target="$cand" && break
  done
  python3 "$STAGE_ROOT/patch_workflow.py" "$wf_target"
  (cd "$repo" && python3 scripts/check_frontend_checklist_gate.py --gate docs/frontend_checklist_gate.json --waivers config/waivers.json && python3 -m unittest tests.test_frontend_checklist_gate -v)
  echo "  NOTE: calibrate gate evidence/paths and refresh MANIFEST.sha256 per target repo policy."
done
echo "DONE found=$found apply=$APPLY"
