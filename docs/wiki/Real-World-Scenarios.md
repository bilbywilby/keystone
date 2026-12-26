# Real-World Scenarios

These are safe example files you can practice with.

| Scenario | File | What it shows |
|---|---|---|
| Timely filing / late claim (CO-29) | `Health/fixtures/claim_fixtures_timely_filing.json` | Claim sent late; check deadline/proof/tolling. |
| Duplicate denial (CO-18) | `Health/fixtures/claim_fixtures_duplicate_denial.json` | Same claim sent again; check original claim/remit. |
| Missing authorization (CO-197) | `Health/fixtures/claim_fixtures_auth_denial.json` | Missing prior auth; check retro-auth/urgency/docs. |
| NSA OON emergency balance bill | `Health/fixtures/claim_fixtures_nsa_oon.json` | Possible No Surprises Act balance-billing issue. |
| 501(r) ECA/FAP timing | `Health/fixtures/claim_fixtures_501r_eca.json` | Collection action before financial assistance process completed. |
| PA Act 252 / IDR escalation | `Health/fixtures/claim_fixtures_pa_act252_idr.json` | Unresolved OON dispute; prepare IDR packet. |
| PA SB1071 coinsurance mismatch | `Health/fixtures/claim_fixtures_sb1071_coinsurance.json` | Coinsurance math may be higher than expected. |
| FDCPA scenario | `Health/fixtures/claim_fixtures_fdpa_scenario.json` | Time-barred collection behavior risk. |
| Zero-payment documented | `Health/fixtures/claim_fixtures_zero_payment_doc.json` | $0 paid but denial reason must be clear. |
| COB/multiline scenarios | `Health/fixtures/claim_fixtures_multiline*.json` / `claim_fixtures_advanced_cob.json` | Coordination of benefits and line-level reconciliation. |
| Clean pass (no issues) | `Health/fixtures/claim_fixtures_clean_pass.json` | Example where amounts reconcile and no findings are listed. |

## Try one
```sh
python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_auth_denial.json
```
