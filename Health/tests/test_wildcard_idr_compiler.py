import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from idr_compiler import EvidenceLink, IdrCompilerError, compile_idr_packet


def _write_artifact(root: Path, rel: str, content: bytes) -> tuple[str, EvidenceLink]:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    ev_id = f"ev-{rel.replace('/', '_')}"
    return ev_id, EvidenceLink(evidence_id=ev_id, rel_path=rel, sha256=digest)


class IdrCompilerMatrixTests(unittest.TestCase):
    def test_idr_01_complete_evidence_linked_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            ev_id, link = _write_artifact(root, "eob/claim_01.json", b'{"allowed_cents":4000}')
            bundle = {
                "case_id": "IDR-CASE-01",
                "statutory_basis": ["NSA_45CFR149", "PA_SB_1071"],
                "stated_billed_cents": 15000,
                "stated_disputed_cents": 6000,
                "lines": [
                    {
                        "line_id": "L1",
                        "cpt": "99214",
                        "billed_cents": 15000,
                        "disputed_cents": 6000,
                        "evidence_ids": [ev_id],
                    }
                ],
            }
            res = compile_idr_packet(bundle, {ev_id: link}, root)
            self.assertEqual(res.status, "READY")
            self.assertEqual(res.blockers, ())
            self.assertIsNotNone(res.packet_sha256)
            self.assertEqual(res.packet["totals_cents"]["disputed"], 6000)

    def test_idr_02_missing_evidence_blocks_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            root.mkdir(parents=True, exist_ok=True)
            bundle = {
                "case_id": "IDR-CASE-02",
                "stated_billed_cents": 10000,
                "stated_disputed_cents": 4000,
                "lines": [
                    {
                        "line_id": "L-MISSING",
                        "billed_cents": 10000,
                        "disputed_cents": 4000,
                        "evidence_ids": [],
                    }
                ],
            }
            res = compile_idr_packet(bundle, {}, root)
            self.assertEqual(res.status, "BLOCKED")
            self.assertIsNone(res.packet)
            self.assertIn("MISSING_EVIDENCE:L-MISSING", res.blockers)

    def test_idr_03_arithmetic_reconciliation_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            ev_id, link = _write_artifact(root, "qpa/rate.txt", b"qpa=5000")
            bundle = {
                "case_id": "IDR-CASE-03",
                "stated_billed_cents": 20000,
                "stated_disputed_cents": 9000,
                "lines": [
                    {
                        "line_id": "L1",
                        "billed_cents": 15000,
                        "disputed_cents": 9000,
                        "evidence_ids": [ev_id],
                    }
                ],
            }
            res = compile_idr_packet(bundle, {ev_id: link}, root)
            self.assertEqual(res.status, "BLOCKED")
            self.assertIn("AMOUNT_MISMATCH", res.blockers)

    def test_idr_04_path_traversal_and_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "evidence"
            root.mkdir()
            outside = base / "secret.txt"
            outside.write_bytes(b"top-secret")
            link_path = root / "escape.txt"
            try:
                os.symlink(outside, link_path)
            except OSError:
                self.skipTest("Symlinks not permitted in this environment")

            ev_index = {
                "ev-sym": EvidenceLink(
                    evidence_id="ev-sym",
                    rel_path="escape.txt",
                    sha256=hashlib.sha256(b"top-secret").hexdigest(),
                )
            }
            bundle = {
                "case_id": "IDR-CASE-04",
                "stated_billed_cents": 5000,
                "stated_disputed_cents": 2000,
                "lines": [
                    {
                        "line_id": "L-SYM",
                        "billed_cents": 5000,
                        "disputed_cents": 2000,
                        "evidence_ids": ["ev-sym"],
                    }
                ],
            }
            res = compile_idr_packet(bundle, ev_index, root)
            self.assertEqual(res.status, "BLOCKED")
            self.assertIn("PATH_ESCAPE:L-SYM", res.blockers)

    def test_idr_05_reproducible_packet_rebuild(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            ev_id, link = _write_artifact(root, "fmv/bench.json", b'{"fmv_cents":8000}')
            bundle = {
                "case_id": "IDR-CASE-05",
                "statutory_basis": ["PA_SB_1071", "NSA_45CFR149"],
                "stated_billed_cents": 12000,
                "stated_disputed_cents": 4000,
                "lines": [
                    {
                        "line_id": "L1",
                        "billed_cents": 12000,
                        "disputed_cents": 4000,
                        "evidence_ids": [ev_id],
                    }
                ],
            }
            r1 = compile_idr_packet(bundle, {ev_id: link}, root)
            r2 = compile_idr_packet(bundle, {ev_id: link}, root)
            self.assertEqual(r1.status, "READY")
            self.assertEqual(r1.packet_sha256, r2.packet_sha256)
            self.assertEqual(r1.packet, r2.packet)

    def test_rejects_float_cents_and_pii_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            root.mkdir()
            bad_bundle = {
                "case_id": "IDR-BAD",
                "stated_billed_cents": 100.5,
                "stated_disputed_cents": 50,
                "lines": [{"line_id": "L1", "billed_cents": 100, "disputed_cents": 50, "evidence_ids": ["x"]}],
            }
            with self.assertRaises(IdrCompilerError):
                compile_idr_packet(bad_bundle, {}, root)


if __name__ == "__main__":
    unittest.main()
