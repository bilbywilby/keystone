# Security & Privacy

## Report a security issue
- Do **not** post secrets, PHI, or exploit details in a public issue.
- If sensitive, contact the repository owner privately first.

## Privacy / PHI
This project is for de-identified audit/testing workflows.
- Never include PHI/PII in fixtures, logs, reports, issues, or commits.
- Redact names, SSNs, member IDs, DOBs, addresses, phone/email, and account numbers.

## Project safety controls
- Stdlib-only tooling (no runtime dependencies)
- No network calls in core tools
- Manifest/SHA-256 integrity gates and fail-closed validators
- CI runs read-only checks (no manifest populate/sync)

## Supported versions
Beta (`master`) — latest pushed commit only.
