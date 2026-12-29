# Direct-Pay Dispute Ledger CLI (stdlib-only)

Deterministic, fail-closed JSONL ledger for direct-to-patient bill disputes (informational only; not legal/financial advice). Uses integer cents, HMAC-SHA256 subject IDs, hash-chained events, atomic 0600 writes, symlink refusal, and flock-guarded appends.

## Commands

```bash
export PYTHONDONTWRITEBYTECODE=1

# 1) Ingest itemized bill lines (HMAC-scrubbed subject ID from salt file)
python3 -m keystone_dispute ingest \
  --bill bill.json --salt-file salt.bin --threshold 0.10 \
  --out dispute_ledger.jsonl

# 2) Compile dispute packet + manifest (appends PACKET_COMPILED)
python3 -m keystone_dispute compile \
  --ledger dispute_ledger.jsonl --case-id CASE123 --packet-id pkt_001 \
  --statutes pa,nsa --out-dir packets/pkt_001

# 3) Verify hash chain + variance math + manifest
python3 -m keystone_dispute verify \
  --ledger dispute_ledger.jsonl --manifest packets/pkt_001/MANIFEST.sha256

# 4) Record dispatch/reply/settlement event
python3 -m keystone_dispute record-reply \
  --ledger dispute_ledger.jsonl --case-id CASE123 --status DISPUTE_SENT \
  --proof-file packets/pkt_001/MANIFEST.sha256

# 5) Summary rollup
python3 -m keystone_dispute summary --ledger dispute_ledger.jsonl --format json
```

## Bill JSON (minimal)
```json
{
  "case_id": "case1",
  "subject_id": "patient-or-account-id",
  "lines": [
    {"line_id":"ln_001","code_system":"CPT","code":"70553","modifiers":["26"],"units":1,
     "billed_cents":245000,"anchor_source":"PA_RA4_GPCI_MPFS_X250","anchor_cents":98000,
     "anchor_effective_date":"2026-01-01","anchor_stale_days":362}
  ]
}
```

## Bundle artifacts (`compile`)
`compile` writes: `packet.json`, `packet.md`, `packet_meta.json`, `benchmark_deltas.jsonl`, `citations.json`, `disclosure_report.json`, and `MANIFEST.sha256` (hashes the bundle files).

## Notes
- `verify` exits `2` on tamper/chain/math/manifest mismatch.
- `record-reply` supports `DISPUTE_SENT|VENDOR_REPLY|SETTLEMENT_CLOSED`.
- Raw PHI identifiers must not be placed in ledger events; `subject_id` is HMAC-scrubbed using the local salt file.
- Tests: `make dispute-smoke`.


## Code overlay / vendor FSM
- `code-overlay` appends a chained `CODE_OVERLAY` event (`--line-id --code --reason --citation --sla-days --hold-until`).
- `record-reply` enforces fail-closed transitions per line (`--line-id --disposition --counter-offer-cents --settled-cents --proof-sha256`).
  - `SETTLEMENT_CLOSED` requires `--settled-cents` and a 64-hex proof sha256 (`--proof-sha256` or `--proof-file`).
