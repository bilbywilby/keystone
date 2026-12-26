# Keystone Health — Real-World Use Cases (Peepaw/Meemaw Friendly)

<!--
Purpose: Step-by-step real-world examples showing how to use Keystone Health tools safely.
Audience: Peepaw/Meemaw (simple path), caregivers, and maintainers (technical path).
Safety: Informational only. No medical/legal/coverage advice. No PHI. No network calls.
-->

## Before you start (safety)
- Use **fake/sample data** when testing. Do not paste SSNs, full DOBs, member IDs, or addresses.
- Keep money values as **integer cents** in JSON (example: `12500` = $125.00).
- This toolkit explains records and calculations; it does **not** decide coverage or appeals.

## Quick map (which file does what)
| Need | Use this | Example |
|---|---|---|
| "I just want it to work" | `scripts/peepaw_meemaw_check.sh` | `sh scripts/peepaw_meemaw_check.sh` |
| Explain one JSON file in plain English | `Health/src/plain_english_summary.py` | `python3 Health/src/plain_english_summary.py --file Health/fixtures/claim_fixtures_missing_info_denial.json` |
| Make a printable report (.md) | `scripts/make_report.sh` | `sh scripts/make_report.sh Health/fixtures/claim_fixtures_missing_info_denial.json` |
| Validate all fixtures | `scripts/validate_all_fixtures.sh` | `sh scripts/validate_all_fixtures.sh` |
| Make a case folder | `scripts/make_case_folder.sh` | `sh scripts/make_case_folder.sh "denial-2026-05" Health/fixtures/claim_fixtures_missing_info_denial.json` |
| Use offline browser app | `app/index.html` / `scripts/open_app.sh` | `sh scripts/open_app.sh` |
| Maintainer full gate | `scripts/run_all_checks.sh` | `PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh` |

## Use case 1 — "My claim was denied for missing information" (CO-16 style)
**When to use:** The notice says missing information / incomplete claim / send records.

1. Run the safe check:
   ```sh
   sh scripts/peepaw_meemaw_check.sh
   ```
2. Make a plain-English summary from the sample:
   ```sh
   python3 Health/src/plain_english_summary.py --file Health/fixtures/claim_fixtures_missing_info_denial.json
   ```
3. Make a report you can print/share (no PHI):
   ```sh
   sh scripts/make_report.sh Health/fixtures/claim_fixtures_missing_info_denial.json
   ```
4. Open the generated `.md` report and write down what info the payer asked for.

**What you get:** a clear summary + evidence checklist + next safe steps (call provider/payer, ask what exact field/document is missing).

## Use case 2 — "Prior authorization was missing / denied"
**When to use:** Notice mentions prior auth, precertification, authorization required.

```sh
python3 Health/src/plain_english_summary.py --file Health/fixtures/claim_fixtures_prior_auth_denial.json
sh scripts/make_report.sh Health/fixtures/claim_fixtures_prior_auth_denial.json
```

**What to check in real life:** auth number, dates covered, CPT/HCPCS/service match, who was responsible to obtain auth (provider vs plan rules per your documents).

## Use case 3 — "Medicare paid some, secondary should be checked (COB)"
**When to use:** Two insurances are involved (Medicare + secondary).

```sh
python3 Health/src/plain_english_summary.py --file Health/fixtures/claim_fixtures_medicare_cob_secondary.json
sh scripts/make_report.sh Health/fixtures/claim_fixtures_medicare_cob_secondary.json
```

**What you get:** a COB-focused summary showing the amounts the record contains (cents-based). Verify against EOBs from both payers.

## Use case 4 — "Emergency bill / possible No Surprises Act issue"
**When to use:** Emergency out-of-network bill looks too high or confusing.

```sh
python3 Health/src/plain_english_summary.py --file Health/fixtures/claim_fixtures_nsa_emergency.json
```

**What to check in real life:** emergency status, in-network vs out-of-network, patient responsibility on EOB, and whether NSA protections may apply (confirm with official sources/plan).

## Use case 5 — "I need a case folder for a real dispute"
**When to use:** You want to keep files organized for one claim.

```sh
sh scripts/make_case_folder.sh "my-claim-2026" Health/fixtures/claim_fixtures_sample.json
```

This creates `cases/my-claim-2026/` with:
- `input/claim.json` (the file you gave)
- `notes.txt` (your notes)
- `summary.txt` (plain-English summary)

## Use case 6 — "I want the easiest visual way" (offline app)
```sh
sh scripts/open_app.sh
```
Then in the browser:
1. Click **Load Sample** (or open your JSON file).
2. Click **Make Plain-English Summary**.
3. Click **Download .md report** or **Print**.

Works offline. No upload.

## Use case 7 — Maintainer/CI verification (before push)
```sh
PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
```

Runs manifest gate, unit tests, leak/manifest guard, and wiki validation.

## Use case 8 — MPFS/GPCI/NCCI pack diff (advanced maintainer)
**When to use:** You have two MPFS/GPCI/NCCI JSONL pack folders and need a deterministic, fail-closed diff report.

```sh
python3 scripts/verify_mpfs_gpci_ncci_pack_diff.py \
  --old Health/fixtures/packs_mpfs/prev \
  --new Health/fixtures/packs_mpfs/current \
  --out /tmp/pack_diff_report.json
```

Exit codes: `0` pass, `1` gate violations (report written), `2` integrity/input error (fail closed).

## Real-world input checklist (what to gather)
- EOB/denial letter (dates, codes, reason codes, amounts)
- Itemized bill (CPT/HCPCS, units, charges)
- Prior auth number/approval (if any)
- Proof of timely filing / submission (if disputing timeliness)
- Call log (who/when/reference #) — see `Health/resources/insurance_call_log_template.json`

## Where to learn more
- `START_HERE.md` — simplest starting point
- `EXPLAINED_FOR_FAMILY.md` — plain language
- `PROJECT_GUIDE.md` — full project map
- `Health/resources/denial_playbook.md` — denial playbook
- `docs/wiki/Home.md` — wiki index

## Exit codes (quick)
| Code | Meaning | What to do |
|---|---|---|
| 0 | OK / pass | Continue |
| 1 | Gate/validation failed (report may exist) | Read errors/report; fix data/process |
| 2 | Integrity/input/usage error (fail closed) | Fix JSON/path/manifest/tamper; do not trust output |
