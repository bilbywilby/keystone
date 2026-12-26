# Reference Resources

Reference data used for fixture design, validation rules, and audit scenarios. These files are **reference aids**, not legal advice and not a substitute for source contracts/regulations.

## Files
- `pa_reference_data.json` — Pennsylvania/federal reference anchors (SOL, FDCPA/FCEUA concepts, NSA, 501(r), common timelines) with source notes.
- `cpt_modifier_reference.json` — common CPT/HCPCS modifier reference used in fixtures (e.g., 26, TC, 59, XU).
- `denial_reason_codes.json` — common claim adjustment/denial reason code examples used for denial-rationale scenarios.

## Usage
```sh
python3 -m json.tool Health/resources/pa_reference_data.json >/dev/null && echo OK
```
