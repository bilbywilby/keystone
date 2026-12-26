# Denial Playbook (Plain English, Real-World)

> This helps organize next steps. It is not legal, medical, or billing advice.

## 1) "Timely filing" (claim sent too late) — CO-29 / similar
**What it means:** Payer says claim was received after deadline.
**Check:**
- Date of service vs date claim was received/submitted.
- Proof of original timely submission (clearinghouse report, portal receipt, fax confirmation, mail proof).
- Contract/plan filing limit and any exception (corrected claim, COB, retro eligibility).
**Do next:** Ask for filing-limit policy in writing; submit proof of timely filing + appeal.
**Related:** `Health/fixtures/claim_fixtures_timely_filing.json`

## 2) "Duplicate claim" — CO-18
**What it means:** Payer says they already processed this claim.
**Check:**
- Is it truly the same service/date/provider/code?
- Was it a corrected claim (modifier/code change) or a different line?
- Original claim number/status.
**Do next:** If corrected, resubmit as corrected claim with reference number; if not duplicate, appeal with line-level proof.
**Related:** `Health/fixtures/claim_fixtures_duplicate_denial.json`

## 3) "Prior authorization missing" — CO-197
**What it means:** Payer says approval was required but missing.
**Check:**
- Was auth required for this code/place of service?
- Do you have auth number/approval screenshot/portal record?
- Was service an emergency (different rules may apply)?
**Do next:** Send auth proof; ask for retro auth review if allowed.
**Related:** `Health/fixtures/claim_fixtures_auth_denial.json`

## 4) Out-of-network emergency / balance bill (No Surprises Act risk)
**What it means:** You may be billed more than in-network cost sharing in protected situations.
**Check:**
- Emergency service? air ambulance? certain non-emergency OON at in-network facility?
- Notice/consent exceptions (if any) and whether valid.
- In-network deductible/coinsurance/copay limits.
**Do next:** Ask payer for QPA/cost-sharing calculation; tell provider billing to pause balance billing pending review.
**Related:** `Health/fixtures/claim_fixtures_nsa_oon.json`

## 5) 501(r) / financial assistance / ECA concern (nonprofit hospital)
**What it means:** Possible issue with charity-care/financial assistance process.
**Check:**
- Was FAP application offered?
- Was AGB/FAP applied?
- Any extraordinary collection actions before screening?
**Do next:** Request FAP, submit application, ask to pause collections.
**Related:** `Health/fixtures/claim_fixtures_501r_eca.json`, `Health/resources/financial_assistance_501r_checklist.md`

## 6) Coinsurance / patient responsibility looks wrong
**What it means:** Math may not match plan terms or EOB.
**Check:**
- Allowed amount, deductible remaining, coinsurance %, copay.
- In-network vs OON.
- Multiple adjustments/write-offs.
**Do next:** Ask for itemized calculation; compare to EOB.
**Related:** `Health/fixtures/claim_fixtures_sb1071_coinsurance.json`

## 7) Missing information / incomplete claim — CO-16
**What it means:** Payer says claim missing data.
**Check:**
- What exact field was missing? (NPI, diagnosis, modifier, COB info, accident info)
- Was it actually missing or payer processing error?
**Do next:** Correct and resubmit/appeal with proof.
**Related:** `Health/fixtures/claim_fixtures_missing_info_denial.json`

## 8) Coordination of benefits (COB) / secondary payer
**What it means:** More than one insurance is involved; wrong order or missing primary EOB can cause denial/underpayment.
**Check:**
- Which plan is primary vs secondary?
- Was primary EOB/RA sent to secondary?
- Do paid/allowed/patient responsibility amounts reconcile across payers?
**Do next:** Submit primary EOB to secondary; ask for COB reconsideration.
**Related:** `Health/fixtures/claim_fixtures_advanced_cob.json`, `Health/fixtures/claim_fixtures_medicare_cob_secondary.json`

## 9) Not covered / benefit exclusion — CO-96
**What it means:** Payer says service not covered.
**Check:**
- Exact exclusion/benefit citation in plan.
- Coding issue (wrong code/modifier) vs true exclusion.
- Medical necessity/exception route.
**Do next:** Request written benefit denial reason; appeal with plan language and supporting docs.
**Related:** `Health/fixtures/claim_fixtures_noncovered_denial.json`

## Evidence to keep (all cases)
- EOB/RA, denial letter, itemized bill
- Claim number/date of service
- Screenshots/portal messages
- Call log/reference numbers
- Proof of mailing/fax/upload
