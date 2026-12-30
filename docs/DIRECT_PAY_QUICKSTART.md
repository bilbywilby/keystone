# Direct-Pay Quickstart (No Insurance)

Use this when you have a self-pay / uninsured bill and want a deterministic, evidence-first dispute packet.

## 1) Prepare a bill JSON
Save as `bill.json`:

```json
{
  "case_id": "CASE-001",
  "provider": "Example Imaging Center",
  "facility_type": "imaging",
  "state": "PA",
  "bill_date": "2026-01-10",
  "billed_cents": 60000,
  "lines": [
    {"code": "99213", "billed_cents": 25000, "date_of_service": "2026-01-10"},
    {"code": "71046", "billed_cents": 35000, "date_of_service": "2026-01-10"}
  ]
}
```

Common aliases also accepted: `line_items/charges/services/items`, `amount_due/total/balance_due` (dollars or cents), `provider_name/facility/hospital`.

## 2) (Optional) Add comparison files
- `mrf.json` (hospital machine-readable file extract / rate rows)
- `gfe.json` (Good Faith Estimate lines/items)
- `benchmark.json` (cash/median/reference rates)
- `crosswalk.json` (rev/chargemaster -> CPT/HCPCS)

## 3) Run one command
```sh
python3 scripts/direct_pay_autopilot.py \
  --bill-json bill.json \
  --mrf-json mrf.json \
  --gfe-json gfe.json \
  --out-dir out/case-001
```

Atomic/locked (recommended for repeat runs):
```sh
python3 scripts/run_direct_pay_autopilot.py --bill-json bill.json --out-dir out/case-001
```

Human-readable terminal summary:
```sh
python3 scripts/direct_pay_autopilot.py --bill-json bill.json --out-dir out/case-001 --summary-format text
```

## 4) Outputs
- `dispute_packet.json` (machine-readable packet, includes `packet_sha256`)
- `settlement_letter_en.txt` / `settlement_letter_es.txt`
- `summary.json` (quick review: gate, statute IDs, next steps)
- Wrapper also writes `MANIFEST.sha256`

## Safety notes
- Informational only; verify amounts, codes, dates, and provider identity before sending.
- Do not include SSNs, full DOBs, or unnecessary personal identifiers in shared files.
- If no valid benchmark exists, the gate degrades to an itemized-bill/cash-rate demand (fail-closed).
