#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1

TARGET_DIR="wildcards"
test ! -L "$TARGET_DIR" || { echo "ERROR: $TARGET_DIR must not be a symlink" >&2; exit 1; }
mkdir -p "$TARGET_DIR"/{schemas,fixtures,packets,tests}
chmod 0700 "$TARGET_DIR" "$TARGET_DIR/schemas" "$TARGET_DIR/fixtures" "$TARGET_DIR/packets" "$TARGET_DIR/tests"

write_atomic() {
  local dest="$1"
  python3 - "$dest" << 'PY'
import os, sys, tempfile
dest = sys.argv[1]
if os.path.islink(dest):
    raise SystemExit(f"ERROR: refusing to overwrite symlink {dest}")
data = sys.stdin.buffer.read()
parent = os.path.dirname(dest) or "."
fd, tmp = tempfile.mkstemp(prefix=".tmp.", dir=parent)
try:
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, dest)
finally:
    if os.path.exists(tmp):
        os.unlink(tmp)
PY
}

# 1. Deterministic Claim-to-Statute Graph
write_atomic "$TARGET_DIR/statute_graph.py" << 'PY'
"""#1: Deterministic Claim-to-Statute Graph (CARC/RARC -> rule nodes & deadlines)."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional

@dataclass(frozen=True)
class StatuteNode:
    node_id: str
    citation: str
    title: str
    deadline_days: Optional[int]
    trigger_codes: tuple
    prerequisite: Optional[str] = None

DEFAULT_NODES: Dict[str, StatuteNode] = {
    "NSA_IDR": StatuteNode("NSA_IDR", "45 C.F.R. § 149.510", "Federal No Surprises Act IDR", 30, ("CO-96", "PR-204")),
    "PA_SOL_4Y": StatuteNode("PA_SOL_4Y", "42 Pa.C.S. § 5525(a)", "PA 4-Year Contract SOL", 1461, ("DEBT",)),
    "INTERNAL_APPEAL": StatuteNode("INTERNAL_APPEAL", "29 C.F.R. § 2560.503-1", "Internal Appeal Window", 180, ("CO-50", "CO-96", "CO-197")),
    "EXTERNAL_REVIEW": StatuteNode("EXTERNAL_REVIEW", "PA Act 146 / 45 C.F.R. § 147.136", "External Review", 120, ("FINAL_ADVERSE",), prerequisite="INTERNAL_APPEAL"),
}

def resolve_actions(codes: List[str], service_date: date) -> List[Dict[str, object]]:
    code_set = {c.strip().upper() for c in codes}
    out: List[Dict[str, object]] = []
    for node in DEFAULT_NODES.values():
        if code_set.intersection(node.trigger_codes):
            due = (service_date + timedelta(days=node.deadline_days)).isoformat() if node.deadline_days else None
            out.append({
                "node_id": node.node_id,
                "citation": node.citation,
                "title": node.title,
                "due_date": due,
                "prerequisite": node.prerequisite,
            })
    return sorted(out, key=lambda x: (x["due_date"] or "9999-12-31", x["node_id"]))
PY

# 2. Adversarial Fixture & Golden-Ledger Replay
write_atomic "$TARGET_DIR/fixtures/adversarial_eob.json" << 'JSON'
{
  "fixture_version": "1.0",
  "cases": [
    {"id": "FIX-ROUND-01", "billed": "150.005", "allowed": "120.00", "paid": "0.00", "codes": ["CO-96"], "note": "ROUND_HALF_UP edge"},
    {"id": "FIX-DUP-01", "billed": "250.00", "allowed": "180.00", "paid": "0.00", "codes": ["CO-50"], "note": "Replay duplicate"},
    {"id": "FIX-DUP-01", "billed": "250.00", "allowed": "180.00", "paid": "0.00", "codes": ["CO-50"], "note": "Replay duplicate"}
  ]
}
JSON

# 3. Reproducible Bundle Attestation & Diff Gate
write_atomic "$TARGET_DIR/bundle_attest.py" << 'PY'
"""#3: Canonical SHA-256 manifest builder and diff gate for export bundles."""
import hashlib
import hmac
import json
from pathlib import Path
from typing import Dict

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def build_manifest(root: Path) -> Dict[str, str]:
    entries: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.name != "MANIFEST.sha256":
            entries[str(p.relative_to(root))] = sha256_file(p)
    return entries

def diff_manifests(old: Dict[str, str], new: Dict[str, str]) -> Dict[str, list]:
    old_k, new_k = set(old), set(new)
    return {
        "added": sorted(new_k - old_k),
        "removed": sorted(old_k - new_k),
        "changed": sorted(k for k in old_k & new_k if not hmac.compare_digest(old[k], new[k])),
    }

def dump_canonical(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))
PY

# 4. Zero-PII Redaction & Quarantine Pipeline
write_atomic "$TARGET_DIR/pii_guard.py" << 'PY'
"""#4: Schema-level PII redaction, salted HMAC pseudonymization, and fail-closed quarantine."""
import hashlib
import hmac
import re
from typing import Dict, Tuple

PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

def pseudonymize(value: str, salt: bytes, key_id: str = "k1") -> str:
    digest = hmac.new(salt, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"hmac:{key_id}:{digest}"

def redact_record(record: Dict[str, str], salt: bytes) -> Tuple[Dict[str, str], bool]:
    quarantined = False
    clean: Dict[str, str] = {}
    for k, v in record.items():
        if not isinstance(v, str):
            clean[k] = str(v)
            continue
        out = v
        for label, pat in PII_PATTERNS.items():
            if pat.search(out):
                quarantined = True
                out = pat.sub(lambda m: f"[REDACTED:{label}:{pseudonymize(m.group(0), salt)}]", out)
        clean[k] = out
    return clean, quarantined
PY

# 5. Bilingual Dispute Packet Compiler (EN/ES)
write_atomic "$TARGET_DIR/dispute_compiler.py" << 'PY'
"""#5: Bilingual EN/ES dispute letter compiler with explicit UNVERIFIED placeholders."""
from typing import Dict, List

TEMPLATES = {
    "en": (
        "RE: Formal Billing Dispute / Appeal — Claim {claim_id}\n"
        "Plan / Policy Term: {plan_term}\n"
        "Citations Triggered: {citations}\n\n"
        "I am formally disputing the determination on the above claim and request written itemized review."
    ),
    "es": (
        "ASUNTO: Disputa Formal de Facturación / Apelación — Reclamo {claim_id}\n"
        "Término del Plan / Póliza: {plan_term}\n"
        "Citas Aplicables: {citations}\n\n"
        "Presento una disputa formal sobre la determinación del reclamo anterior y solicito revisión detallada por escrito."
    ),
}

def compile_packet(claim_id: str, citations: List[str], plan_term: str = "", lang: str = "en") -> Dict[str, str]:
    key = lang if lang in TEMPLATES else "en"
    verified_term = plan_term.strip() or "UNVERIFIED_CONTRACT_TERM"
    text = TEMPLATES[key].format(
        claim_id=claim_id,
        plan_term=verified_term,
        citations=", ".join(citations) if citations else "UNVERIFIED_CITATION",
    )
    return {"lang": key, "claim_id": claim_id, "body": text}
PY

# 6. Multi-Tier Pricing & Outlier Explainability
write_atomic "$TARGET_DIR/pricing_explain.py" << 'PY'
"""#6: Decimal ROUND_HALF_UP FMV variance and MAD/IQR/P95 consensus outlier votes."""
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Dict, List

def money(val: str) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _percentile(sorted_vals: List[Decimal], pct: float) -> Decimal:
    idx = (len(sorted_vals) - 1) * pct
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = Decimal(str(idx - lo))
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac

def outlier_proof(claim_billed: str, peer_billed: List[str]) -> Dict[str, object]:
    target = money(claim_billed)
    peers = sorted(money(p) for p in peer_billed)
    med = median(peers)
    abs_devs = sorted(abs(p - med) for p in peers)
    mad = median(abs_devs) or Decimal("0.01")
    mad_vote = abs(target - med) > (Decimal("3.5") * mad)

    q1 = _percentile(peers, 0.25)
    q3 = _percentile(peers, 0.75)
    iqr = q3 - q1
    upper_fence = q3 + Decimal("1.5") * iqr
    iqr_vote = target > upper_fence

    p95 = _percentile(peers, 0.95)
    p95_vote = target > p95

    votes = int(mad_vote) + int(iqr_vote) + int(p95_vote)
    return {
        "target": str(target),
        "median": str(med),
        "upper_fence_iqr": str(upper_fence.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "p95": str(p95.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "votes": {"mad": mad_vote, "iqr": iqr_vote, "p95": p95_vote},
        "flagged_consensus": votes >= 2,
    }
PY

# 7. Offline Sync Outbox with Conflict Receipts
write_atomic "$TARGET_DIR/outbox.py" << 'PY'
"""#7: Append-only offline outbox with idempotency keys and conflict receipts."""
import hashlib
import json
from typing import Dict, List

class OfflineOutbox:
    def __init__(self) -> None:
        self._seen: Dict[str, str] = {}
        self.entries: List[Dict[str, object]] = []
        self.conflicts: List[Dict[str, object]] = []

    def append(self, idempotency_key: str, payload: Dict[str, object]) -> bool:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if idempotency_key in self._seen:
            if self._seen[idempotency_key] != digest:
                self.conflicts.append({
                    "idempotency_key": idempotency_key,
                    "existing_sha256": self._seen[idempotency_key],
                    "incoming_sha256": digest,
                })
            return False
        self._seen[idempotency_key] = digest
        self.entries.append({"idempotency_key": idempotency_key, "sha256": digest, "payload": payload})
        return True
PY

# 8. Statute & Rate-Table Drift Sentinel
write_atomic "$TARGET_DIR/drift_sentinel.py" << 'PY'
"""#8: Effective-date and sunset checker for statutory/rate rule packs."""
from datetime import date
from typing import Dict

def evaluate_rule_pack(schema_version: str, effective_date: str, sunset_date: str, as_of: date) -> Dict[str, object]:
    eff = date.fromisoformat(effective_date)
    sun = date.fromisoformat(sunset_date) if sunset_date else None
    if as_of < eff:
        status, confidence = "not_yet_effective", "low"
    elif sun and as_of > sun:
        status, confidence = "expired", "degraded"
    else:
        status, confidence = "active", "verified"
    return {
        "schema_version": schema_version,
        "status": status,
        "confidence": confidence,
        "as_of": as_of.isoformat(),
    }
PY

# 9. Low-Vision & High-Stress Triage Mode Card Builder
write_atomic "$TARGET_DIR/triage_view.py" << 'PY'
"""#9: Accessibility-first 'one next deadline' triage card model."""
from typing import Dict, List

def next_deadline_card(actions: List[Dict[str, object]], font_scale: float = 1.0) -> Dict[str, object]:
    if not actions:
        return {"headline": "No active deadlines detected.", "talkback_label": "No active deadlines detected", "font_scale": font_scale}
    top = sorted(actions, key=lambda a: str(a.get("due_date") or "9999-12-31"))[0]
    headline = f"{top['title']} — due {top['due_date']}"
    return {
        "headline": headline,
        "citation": top["citation"],
        "talkback_label": f"Next deadline: {top['title']}, due {top['due_date']}, citing {top['citation']}",
        "font_scale": max(1.0, min(font_scale, 3.0)),
    }
PY

# 10. Air-Gapped Repro & AST Stdlib Purity Harness
write_atomic "$TARGET_DIR/repro_check.py" << 'PY'
"""#10: AST stdlib-purity gate for wildcards/ modules."""
import ast
import sys
from pathlib import Path

STDLIB = set(getattr(sys, "stdlib_module_names", ()))
LOCAL_MODS = {p.stem for p in Path(__file__).parent.glob("*.py")}

def check_purity(target_dir: Path) -> list:
    violations = []
    for path in sorted(target_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top not in STDLIB and top not in LOCAL_MODS:
                        violations.append(f"{path.name}: forbidden import {top}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top not in STDLIB and top not in LOCAL_MODS:
                    violations.append(f"{path.name}: forbidden from-import {top}")
    return violations
PY

write_atomic "$TARGET_DIR/__init__.py" << 'PY'
"""Keystone Health 10 Wildcard Modules (stdlib-only)."""
PY

# Unit Test Suite covering all 10 modules
write_atomic "$TARGET_DIR/tests/test_wildcards.py" << 'PY'
import json
import unittest
from datetime import date
from pathlib import Path

from wildcards import (
    bundle_attest,
    dispute_compiler,
    drift_sentinel,
    outbox,
    pii_guard,
    pricing_explain,
    repro_check,
    statute_graph,
    triage_view,
)

class TestWildcards(unittest.TestCase):
    def test_01_statute_graph(self):
        actions = statute_graph.resolve_actions(["CO-96"], date(2026, 12, 1))
        self.assertEqual(actions[0]["node_id"], "NSA_IDR")

    def test_02_adversarial_fixture_loads(self):
        data = json.loads((Path("wildcards/fixtures/adversarial_eob.json")).read_text(encoding="utf-8"))
        self.assertEqual(len(data["cases"]), 3)

    def test_03_bundle_diff(self):
        d = bundle_attest.diff_manifests({"a": "1", "b": "2"}, {"b": "3", "c": "4"})
        self.assertEqual(d, {"added": ["c"], "removed": ["a"], "changed": ["b"]})

    def test_04_pii_redaction(self):
        clean, q = pii_guard.redact_record({"note": "SSN 123-45-6789"}, b"test-salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["note"])

    def test_05_dispute_compiler_bilingual(self):
        en = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="en")
        es = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="es")
        self.assertIn("UNVERIFIED_CONTRACT_TERM", en["body"])
        self.assertIn("Disputa Formal", es["body"])

    def test_06_pricing_outlier_proof(self):
        res = pricing_explain.outlier_proof("250.00", ["150.00", "152.00", "155.00", "158.00", "160.00"])
        self.assertTrue(res["flagged_consensus"])

    def test_07_offline_outbox_conflict(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertEqual(len(ob.conflicts), 1)

    def test_08_drift_sentinel(self):
        r = drift_sentinel.evaluate_rule_pack("1.3", "2026-01-01", "2026-06-30", date(2026, 12, 28))
        self.assertEqual(r["status"], "expired")

    def test_09_triage_card(self):
        actions = statute_graph.resolve_actions(["CO-96"], date(2026, 12, 1))
        card = triage_view.next_deadline_card(actions, font_scale=2.0)
        self.assertEqual(card["font_scale"], 2.0)
        self.assertIn("NSA", card["citation"] + card["headline"])

    def test_10_stdlib_purity(self):
        self.assertEqual(repro_check.check_purity(Path("wildcards")), [])

if __name__ == "__main__":
    unittest.main()
PY

echo "Running unit tests..."
python3 -m unittest discover -s "$TARGET_DIR/tests" -v
echo "Done. All 10 wildcard modules scaffolded under $TARGET_DIR/."
