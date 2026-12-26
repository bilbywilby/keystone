#!/bin/sh
set -eu
umask 077

# Purpose: Create a safe case folder (input/notes/summary) for one claim.
# Use case: "I want to organize one real-world dispute without mixing files."
# Example: sh scripts/make_case_folder.sh "my-claim-2026" Health/fixtures/claim_fixtures_sample.json
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

if [ $# -lt 1 ]; then
  echo "Usage: sh scripts/make_case_folder.sh CASE_NAME [DEST_DIR]"
  echo "Example: sh scripts/make_case_folder.sh mom-claim-2025 ./my-cases"
  exit 2
fi

CASE_NAME="$1"
DEST_DIR="${2:-$PWD/cases}"
SAFE_NAME=$(printf '%s' "$CASE_NAME" | tr ' /' '__' | tr -cd 'A-Za-z0-9._-')
if [ -z "$SAFE_NAME" ]; then
  echo "Invalid case name."
  exit 1
fi

CASE_DIR="$DEST_DIR/$SAFE_NAME"
if [ -e "$CASE_DIR" ]; then
  echo "Already exists: $CASE_DIR"
  exit 1
fi

mkdir -p "$CASE_DIR/notes" "$CASE_DIR/documents"
cp "$REPO_ROOT/Health/resources/case_intake_template.json" "$CASE_DIR/case_intake.json"
cp "$REPO_ROOT/Health/resources/appeal_checklist_reference.json" "$CASE_DIR/appeal_checklist.json"
cp "$REPO_ROOT/Health/resources/phone_script_plain_english.md" "$CASE_DIR/phone_script.md"
cp "$REPO_ROOT/Health/resources/dispute_letter_template.md" "$CASE_DIR/dispute_letter_template.md"

cat > "$CASE_DIR/notes/README.txt" << 'TXT'
Keep copies of EOB/bill/letters here.
Do NOT put Social Security numbers, full DOB, or full medical records in shared/public places.
Write down call date/time, person, reference number, and next step.
TXT

echo "Created case folder: $CASE_DIR"
echo "Next: fill in case_intake.json (use de-identified info)."
