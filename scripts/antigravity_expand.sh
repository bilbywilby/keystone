#!/bin/sh
# Purpose: Omnipresent expansion driver for the Keystone Health wildcard scaffold.
# Use case: one-stop verification (unit tests, wildcard gate, manifest gate)
#           plus a human-usable capability map (domain grouping, action inventory,
#           flagship demo payloads) for the real-world surface of the repo.
# Example: sh scripts/antigravity_expand.sh
set -eu
umask 077

usage() {
  cat <<'EOF'
Usage: sh scripts/antigravity_expand.sh [REPO_ROOT] [options]

Options:
  --no-tests      skip the wildcards unit test discovery run
  --no-gate       skip scripts/audit_wildcards_gate.py
  --no-manifest   skip the MANIFEST.sha256 gate (sh scripts/verify_manifest_gate.sh)
  --domain KEYWORD  restrict the capability map to the given domain keyword(s)
                   (repeatable; keywords: billing, dispute, deadline, fap,
                    bill-integrity, statutes)
  -h, --help     show this help
EOF
}

REPO_ROOT=""
SKIP_TESTS=0
SKIP_GATE=0
SKIP_MANIFEST=0
DOMAIN_FILTERS=""
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --no-tests)
      SKIP_TESTS=1
      shift
      ;;
    --no-gate)
      SKIP_GATE=1
      shift
      ;;
    --no-manifest)
      SKIP_MANIFEST=1
      shift
      ;;
    --domain)
      shift
      if [ $# -eq 0 ]; then
        echo "error: --domain requires a keyword" >&2
        exit 2
      fi
      DOMAIN_FILTERS="$DOMAIN_FILTERS $1"
      shift
      ;;
    --*)
      echo "unknown option: $1" >&2
      exit 2
      ;;
    *)
      if [ -z "$REPO_ROOT" ]; then
        REPO_ROOT="$1"
      else
        echo "unexpected argument: $1" >&2
        exit 2
      fi
      shift
      ;;
  esac
done

if [ -z "$REPO_ROOT" ]; then
  REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
fi
cd "$REPO_ROOT"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required" >&2
  exit 2
fi

echo "== Keystone Health omnipotent expansion driver =="
echo "repo: $REPO_ROOT"

echo
echo "== wildcard unit tests =="
if [ "$SKIP_TESTS" -eq 0 ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s wildcards/tests -p 'test_*.py'
else
  echo "(skipped by --no-tests)"
fi

echo
echo "== wildcard gate (scripts/audit_wildcards_gate.py) =="
if [ "$SKIP_GATE" -eq 0 ]; then
  python3 scripts/audit_wildcards_gate.py
else
  echo "(skipped by --no-gate)"
fi

echo
echo "== manifest gate (sh scripts/verify_manifest_gate.sh) =="
if [ "$SKIP_MANIFEST" -eq 0 ]; then
  sh scripts/verify_manifest_gate.sh
else
  echo "(skipped by --no-manifest)"
fi

# --- capability map + action inventory (python3, stdlib only) -----------------
# Normalize domain filters: space separated, no duplicates.
DOMAIN_SET=""
for kw in $DOMAIN_FILTERS; do
  case " $DOMAIN_SET " in
    *" $kw "*) ;;
    *) DOMAIN_SET="$DOMAIN_SET $kw" ;;
  esac
done
set -- $DOMAIN_SET
python3 - "$@" << 'PY'
import re
import sys

sys.path.insert(0, ".")

from wildcards.action_registry import ACTION_METADATA

filters = set(sys.argv[1:])
DOMAINS = [
    ("billing", re.compile(r"charge|fee|price|reprice|benchmark|rate|shadow|medicare|oop|deductible")),
    ("dispute", re.compile(r"dispute|appeal|letter|packet|preflight|counter|offer|savings|handoff|timeline")),
    ("deadline", re.compile(r"clock|deadline|tolling|response_sla|hold|escrow|sol_days")),
    ("fap", re.compile(r"fap|charity|financial_assistance|medicaid|income|fpl")),
    ("bill-integrity", re.compile(r"itemized|duplicate|npi|completeness|anomaly|luhn")),
    ("statutes", re.compile(r"statute|carc|rarr|ncc|bundl|mue|citation")),
]
ORDER = [name for name, _ in DOMAINS]


def domains_for(name, meta):
    hay = " ".join([name] + [meta.get(lang, {}).get("summary", "") for lang in ("en", "es")]).lower()
    matched = [d for d, pat in DOMAINS if pat.search(hay)]
    if filters:
        matched = [d for d in ORDER if d in filters and d in matched]
    return matched


groups = {}
for name in sorted(ACTION_METADATA):
    meta = ACTION_METADATA[name]
    en = meta.get("en", {})
    es = meta.get("es", {})
    for d in domains_for(name, meta):
        groups.setdefault(d, []).append((name, en.get("label", name), en.get("summary", "")))

if filters:
    print("== capability map (filtered) ==")
else:
    print("== capability map ==")
for d in ORDER:
    if filters and d not in filters:
        continue
    items = groups.get(d, [])
    if not items:
        continue
    print()
    print(d + ":")
    for name, label, summary in items:
        print(f"  - {name}: {label}")
        if summary:
            print(f"      {summary}")

print()
print("== action inventory ==")
print("action | EN | ES | category | summary")
for name in sorted(ACTION_METADATA):
    meta = ACTION_METADATA[name]
    en = meta.get("en", {})
    es = meta.get("es", {})
    print(" | ".join([
        name,
        en.get("label", ""),
        es.get("label", ""),
        en.get("category", ""),
        (en.get("summary", "") or "")[:90],
    ]))
PY

# --- flagship demos (human-usable, via the stable wc_api CLI wrapper) ----------
echo
echo "== flagship demos =="
echo "-- demo: shadow_eob_reprice (within threshold at exact 10% ceiling) --"
echo '{"lines":[{"line_id":"L1","code":"99214","units":1,"billed_total_cents":11000,"benchmarks":{"STATE_MEDIAN":10000}}],"threshold_bps":1000}' | sh scripts/wc_api.sh --action shadow_eob_reprice

echo "-- demo: itemized_bill_gate (no itemized lines -> blocked, demand template) --"
echo '{"claim_id":"C1","lines":[]}' | sh scripts/wc_api.sh --action itemized_bill_gate

echo
echo "== usage hints =="
cat <<'EOF'
  List all actions (JSON):            sh scripts/wc_api.sh --list-actions
  Describe actions (EN):            sh scripts/wc_api.sh --list-actions --describe --lang en
  Dispatch one action (stdin JSON): echo '{"lines":[]}' | sh scripts/wc_api.sh --action <action>
  Wildcard unit tests:              PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s wildcards/tests -p 'test_*.py'
  Wildcard gate:                   python3 scripts/audit_wildcards_gate.py
  Manifest gate:                   sh scripts/verify_manifest_gate.sh
EOF
