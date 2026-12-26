# Start Here (Peepaw & Meemaw)

This folder helps check medical bills/claims for common problems. It does **not** give legal or medical advice. It helps you organize facts.

## What you need
- A phone/computer with Python 3 installed (Termux is fine).
- Your bill/EOB/claim info (use copies; do not put real private info into shared files).

## The easy way (one command)
Open a terminal in this folder and run:

```sh
sh scripts/peepaw_meemaw_check.sh
```

## Easy app (phone/browser)
Open `app/index.html` in a browser, or run:
```sh
sh scripts/open_app.sh
```
Then open `http://localhost:8080`. Pick a claim JSON file and it will explain it in plain English.

## Check one of your files
```sh
sh scripts/check_my_file.sh YOUR_FILE.json
```
This shows if the file is OK and also gives a plain-English summary.

## Make a printable report
```sh
sh scripts/make_report.sh YOUR_FILE.json my-report.md
```
This creates a Markdown report you can print or share (keep private info out).

It will:
1. Check that the files in this project are not damaged.
2. Check the example claim files.
3. Tell you "ALL CHECKS PASSED" if everything is okay.

## Check one claim file (plain English)
If you have an audit JSON file (an output file), run:

```sh
python3 Health/src/validate_audit_json.py YOUR_FILE.json
```

- If it says `OK`, the file format looks good.
- If it says `FAIL`, it will list what is missing or wrong.

## See a plain-English summary
```sh
python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_nsa_oon.json
```
This shows the bill amounts, problems found, and what to do next in simple words.

## Make a safe case folder
```sh
sh scripts/make_case_folder.sh my-case ./cases
```
This creates a folder with a checklist, intake template, phone script, and letter template (use de-identified info only).

## What to gather (real-world checklist)
- Claim number and dates of service
- Bill/EOB (Explanation of Benefits)
- Denial reason codes (like CO-29, CO-97, CO-197)
- What was billed, allowed, paid, and what they say you owe
- Any letters, authorization numbers, or proof you sent the claim

See: `Health/resources/appeal_checklist_reference.json` and `Health/resources/case_intake_template.json`.

## Safety
- Do **not** share Social Security numbers, full DOB, or full medical records in public.
- Use the template in `Health/resources/case_intake_template.json` with de-identified info.
- If a bill looks wrong, keep copies and contact the provider/payer for a written explanation.

## More help
- `docs/USE_CASES.md` — real-world step-by-step examples
- `docs/FILE_GUIDE.md` — what each file is for
## Common errors (quick fixes)
- **"command not found: python3"** — install Python 3, then run the command again.
- **"No such file"** — check the path. Run commands from the repo root (`Keystone Health/`).
- **JSON error / "invalid JSON"** — the file may have a missing comma/quote. Use a sample fixture first to confirm the tool works.
- **"FAIL" or exit code 2** — integrity/input problem (bad manifest, tampered file, bad format). Fix the input; do not trust the result.
- **"No diff/violations" but numbers look wrong** — the tool only checks what the file contains. Confirm the source EOB/bill values.
- **Worried about privacy** — do not paste SSNs, full DOBs, member IDs, or addresses. Use de-identified data.

