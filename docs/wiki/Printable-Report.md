# Printable Report

## Make a report (command line)
```sh
sh scripts/make_report.sh Health/fixtures/claim_fixtures_nsa_oon.json my-report.md
```

## Make a report (app)
1. Open `app/index.html`.
2. Load a claim JSON file.
3. Click **Download report (.md)** or **Print this summary**.

## What's in the report
- Claim/date
- Billed/allowed/paid/patient responsibility/amount in question
- Problems found (plain English + what to do next)
- Checklist of what to gather
- Safety note

Keep private info out of shared reports.
