# Real-World Use Cases: Metadata Correlations & Datasets (Scrubbed)

<!--
Purpose: Practical local-analysis use cases for denial/blocker metadata correlations.
Safety: Scrubbed tokens only (tok_*). No PHI. No telemetry. k-anonymity suppression (default k>=5).
Note: Associations only; NOT causal claims.
-->

## Inputs (local, scrubbed)
- `unknowns_ledger.jsonl` — validated UNVERIFIED_CONTRACT_TERM blockers (`tok_*` claim tokens only)
- `denials.json` / JSONL — rows like `{"claim_token":"tok_...","denial_code":"CO-16"}`

## Command
```sh
python3 scripts/generate_metadata_correlations.py \
  --ledger unknowns.jsonl \
  --denials denials.json \
  --k 5 \
  --out-json /tmp/corr.json \
  --out-csv /tmp/corr.csv
```

## Datasets produced (deterministic)
| Dataset | Use case (real world) | Example question |
|---|---|---|
| `denial_code__x__artifact_type` | See which missing artifacts co-occur with denial types | "Do CO-16 denials often co-occur with missing EOC/SBC terms?" |
| `denial_code__x__term_domain` | Target VoB questions by denial pattern | "When PR-96 appears, is COINSURANCE/OOP_MAX often unverified?" |
| `denial_code__x__rating_area` | Spot regional contract-verification gaps (only if data exists) | "Are RA3 cases more often missing accumulator terms?" |
| `artifact_type__x__term_domain` | Find which docs are needed for which contract terms | "Is YTD_ACCUMULATOR usually tied to OOP_MAX/DEDUCTIBLE blockers?" |
| `term_domain__x__blocking_severity` | Prioritize calls/work | "Which missing terms most often create HARD_BLOCKs?" |

## How to use safely
1. Run locally on scrubbed data only.
2. Keep `k>=5` for any shared/aggregated output; counts `<k` are suppressed as `<k>`.
3. Use results to prioritize VoB calls (`generate_vob_prompts.py`) and evidence collection.
4. Do **not** treat lift/jaccard as causation or legal/coverage proof.
5. If a count is suppressed, collect more local cases before sharing aggregate summaries.

## Resilience notes
- Input is fail-closed: invalid blocker records are rejected.
- Output is deterministic for same inputs (`sort_keys`/sorted rows).
- CSV/JSON written atomically (temp + replace).
