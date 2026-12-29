from __future__ import annotations

import hashlib
import hmac


def scrub_records(
    records: list[dict[str, str]],
    salt: bytes,
    sensitive_keys: tuple[str, ...] = ("member_id", "ssn", "dob", "name"),
    min_cohort_k: int = 5,
) -> dict[str, object]:
    if len(salt) < 16:
        raise ValueError("salt must be at least 16 bytes")
    scrubbed: list[dict[str, str]] = []
    redaction_counts = {k: 0 for k in sensitive_keys}

    for rec in records:
        out: dict[str, str] = {}
        for k, v in rec.items():
            if k in sensitive_keys and v:
                token = hmac.new(salt, f"{k}:{v}".encode("utf-8"), hashlib.sha256).hexdigest()[:12]
                out[k] = f"HMAC_{token}"
                redaction_counts[k] += 1
            else:
                out[k] = v
        scrubbed.append(out)

    cohort_ok = len(records) >= min_cohort_k
    return {
        "records": scrubbed,
        "redaction_counts": redaction_counts,
        "cohort_size": len(records),
        "k_anonymous_ok": cohort_ok,
    }
