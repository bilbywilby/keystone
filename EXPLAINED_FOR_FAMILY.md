# Explained for Family (Peepaw & Meemaw)

This guide explains what this project is, what it checks, and how to use it.

## What this project is
Keystone Health is a small "bill checker" toolkit. It helps you look at medical claim/bill information and spot common problems like:
- A bill sent too late (timely filing / deadline problem)
- A claim denied twice by mistake (duplicate)
- Missing approval/authorization
- Balance-billing problems (No Surprises Act / emergency OON situations)
- Hospital charity-care/collection timing problems (501(r))
- Coinsurance/math problems (you were charged more than expected)
- Missing or unclear denial reasons

It does **not** replace a lawyer, doctor, or insurance company. It helps you organize the facts.

## What is in this folder (simple map)
- `START_HERE.md` — easiest place to begin.
- `scripts/peepaw_meemaw_check.sh` — one command to make sure the project is working.
- `scripts/check_my_file.sh` — checks one file and explains it in plain English.
- `Health/fixtures/` — example claim files (safe, fake examples).
- `Health/resources/` — reference lists (codes, rules, checklists, plain-English words).
- `Health/src/` — the engine/program code.
- `Health/tests/` — automatic checks that make sure the code still works.
- `MANIFEST.sha256` — a "fingerprint" list used to detect damaged/changed files.

## What the main checks mean
When you run `sh scripts/peepaw_meemaw_check.sh`:
- **Project files look good** = important files match their saved fingerprints.
- **Example claim files look good** = the example bills/claims still pass the rules.
- **Safety guard passed** = the project did not find missing safety records or obvious leaked secrets.

If something fails, stop and show the message to someone you trust.

## Common words (plain English)
- **EOB**: the insurance paper that says what they paid and what you may owe.
- **Denied**: insurance said "no" (or did not pay).
- **Appeal**: asking insurance to look again.
- **Prior authorization**: approval needed before care.
- **Coinsurance**: your percent share of the cost.
- **Out of network**: not in your plan's usual doctor/hospital list.

More words: `Health/resources/common_words_plain_english.json`

## What to gather before you call or appeal
Use this checklist: `Health/resources/appeal_checklist_reference.json`

Gather:
1. Claim number and date of service.
2. The bill and the EOB.
3. Denial code/reason (example: CO-29 late filing, CO-197 missing authorization, CO-18 duplicate).
4. Amount billed, amount allowed, amount paid, amount they say you owe.
5. Proof you sent it (if needed), authorization numbers, and notes from calls.

## Example files you can practice with
- `Health/fixtures/claim_fixtures_timely_filing.json` — sent too late (CO-29).
- `Health/fixtures/claim_fixtures_duplicate_denial.json` — duplicate claim (CO-18).
- `Health/fixtures/claim_fixtures_auth_denial.json` — missing authorization (CO-197).
- `Health/fixtures/claim_fixtures_nsa_oon.json` — out-of-network emergency / No Surprises Act issue.
- `Health/fixtures/claim_fixtures_501r_eca.json` — hospital financial-assistance/collection timing issue.

Try:
```sh
sh scripts/check_my_file.sh Health/fixtures/claim_fixtures_nsa_oon.json
```

## Safety rules
- Do not put Social Security numbers, full birthdays, or full medical records in shared files.
- Use `Health/resources/case_intake_template.json` and replace real info with safe placeholders.
- Keep copies of bills, EOBs, and letters.

## If something looks wrong
1. Do not panic.
2. Save the bill/EOB.
3. Write down the claim number and date.
4. Ask the provider/insurance for a written explanation.
5. Use the checklist and keep notes of who you spoke to and when.
