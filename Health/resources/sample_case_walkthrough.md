# Sample Case Walkthrough (Plain English)

This is a fake example to show the process.

## The situation
Peepaw got an emergency room bill for $4,800. Insurance paid $1,680 and the hospital says he owes $420, but the bill also shows confusing out-of-network charges.

## Step 1 — Gather papers
- EOB from insurance
- Hospital bill
- Claim number and date of service (2025-04-18)

## Step 2 — Run the easy check
```sh
sh scripts/peepaw_meemaw_check.sh
```

## Step 3 — Make a case folder
```sh
sh scripts/make_case_folder.sh peepaw-er-bill ./cases
```

## Step 4 — Check the example file
```sh
sh scripts/check_my_file.sh Health/fixtures/claim_fixtures_nsa_oon.json
```

## Step 5 — Make a printable report
```sh
sh scripts/make_report.sh Health/fixtures/claim_fixtures_nsa_oon.json peepaw-report.md
```

## Step 6 — What the report says (plain English)
- Billed: $4,800.00
- Allowed: $2,100.00
- Paid: $1,680.00
- Patient may owe: $420.00
- Amount in question: $2,700.00
- Problem: Possible No Surprises Act out-of-network emergency balance-billing issue.

## Step 7 — What to do next
- Call insurance and ask for the QPA/cost-sharing explanation (use `Health/resources/phone_script_plain_english.md`).
- Ask for the denial/review reason in writing.
- Use the dispute letter template if needed (`Health/resources/dispute_letter_template.md`).
- Keep notes (date/time, who you spoke with, reference number).

## Safety
Do not put Social Security numbers or full medical records in shared files.
