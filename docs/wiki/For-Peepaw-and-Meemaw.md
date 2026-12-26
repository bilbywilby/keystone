# For Peepaw & Meemaw (Plain English)

## What this is
A helper for medical bills and insurance claim problems. It helps you organize facts and spot common issues. It is **not** legal or medical advice.

## Easy buttons (commands)
Open terminal in the project folder.

### 1) Make sure everything is working
```sh
sh scripts/peepaw_meemaw_check.sh
```
You want to see: `ALL CHECKS PASSED`.

### 2) Check one file
```sh
sh scripts/check_my_file.sh YOUR_FILE.json
```
It will tell you if the file is OK and explain it in plain words.

### 3) See a plain-English summary
```sh
python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_nsa_oon.json
```

## If a bill looks wrong
1. Save the bill and EOB.
2. Write down claim number, dates, and who you talked to.
3. Ask for the denial reason in writing.
4. Use the checklist: `Health/resources/appeal_checklist_reference.json`.
5. Do not send private info (SSN/full DOB) to public places.

## Safety
- Use copies.
- Keep private info private.
- When in doubt, ask a trusted family member or professional.
