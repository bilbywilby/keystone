"""Human-readable verifier for manifest + packet hash (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest_dir(root: Path) -> Dict[str, Any]:
    root = Path(root)
    manifest = root / "MANIFEST.sha256"
    checks: List[Dict[str, Any]] = []
    if not manifest.is_file():
        return {"engine": "packet_verifier", "ok": False, "reason": "MISSING_MANIFEST", "checks": [], "summary": "FAIL: MANIFEST.sha256 missing."}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            checks.append({"file": line, "ok": False, "reason": "BAD_LINE"}); continue
        expected, rel = parts
        target = root / rel
        if not target.is_file():
            checks.append({"file": rel, "ok": False, "reason": "MISSING"}); continue
        actual = _sha256(target)
        checks.append({"file": rel, "ok": actual == expected, "reason": "OK" if actual == expected else "HASH_MISMATCH"})
    ok = all(c["ok"] for c in checks) and bool(checks)
    # optional packet_sha256 verification
    packet_sha_ok = None
    pkt = root / "dispute_packet.json"
    if pkt.is_file():
        try:
            obj = json.loads(pkt.read_text(encoding="utf-8"))
            expected = obj.get("packet_sha256")
            if isinstance(expected, str):
                payload = {k: v for k, v in obj.items() if k != "packet_sha256"}
                actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
                packet_sha_ok = actual == expected
                checks.append({"file": "dispute_packet.json(packet_sha256)", "ok": packet_sha_ok, "reason": "OK" if packet_sha_ok else "PACKET_HASH_MISMATCH"})
                ok = ok and packet_sha_ok
        except Exception as e:
            checks.append({"file": "dispute_packet.json(packet_sha256)", "ok": False, "reason": f"ERROR:{e}"})
            ok = False
    bad = [c for c in checks if not c.get("ok")]
    return {"engine": "packet_verifier", "ok": ok, "check_count": len(checks), "bad_count": len(bad), "checks": checks,
            "summary": ("PASS: all checks verified." if ok else f"FAIL: {len(bad)} check(s) failed."),
            "next_steps": [] if ok else ["Do not send packet; regenerate artifacts and re-verify manifest/hash."],
            "disclaimer": "Informational only. Verification checks file integrity, not legal correctness."}
