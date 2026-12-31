import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

health_dir = Path(__file__).resolve().parents[1]
repository_dir = health_dir.parent
sys.path.insert(0, str(health_dir))
if str(repository_dir) not in sys.path:
    sys.path.insert(0, str(repository_dir))
from src import idr_packet_cli as cli


class TestIDRPacketCLI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.exhibits_dir = self.root / "exhibits"
        self.exhibits_dir.mkdir(mode=0o700)
        self.out_dir = self.root / "out"

        exhibit_bytes = b"EOB-2026-001 QPA disclosure excerpt"
        (self.exhibits_dir / "ex1.txt").write_bytes(exhibit_bytes)
        self.exhibit_sha = hashlib.sha256(exhibit_bytes).hexdigest()
        self.packet_path = self.root / "packet.json"
        self.packet_path.write_text(json.dumps({
            "packet_id": "IDR-2026-042",
            "schema_version": "1.0",
            "exhibits": [{
                "id": "EX-01",
                "path": "ex1.txt",
                "sha256": self.exhibit_sha,
                "rationale": "Supports QPA calculation dispute under 45 CFR 149.510",
            }],
        }), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_export_bundle_atomic_verified_and_private(self) -> None:
        rc = cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--format", "jsonl", "--format", "html", "--format", "json", "--strict"])
        self.assertEqual(rc, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out_dir).st_mode), 0o700)
        for name in ("packet.jsonl", "packet.html", "packet.resolved.json", "MANIFEST.sha256"):
            path = self.out_dir / name
            self.assertTrue(path.exists())
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(cli.main(["verify-manifest", "--dir", str(self.out_dir)]), 0)

    def test_manifest_detects_tampering_and_unlisted_artifact(self) -> None:
        self.assertEqual(cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir)]), 0)
        (self.out_dir / "packet.html").write_text("tampered", encoding="utf-8")
        self.assertEqual(cli.main(["verify-manifest", "--dir", str(self.out_dir)]), 1)

        cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir)])
        (self.out_dir / "unlisted.txt").write_text("extra", encoding="utf-8")
        ok, errors = cli.verify_manifest(self.out_dir)
        self.assertFalse(ok)
        self.assertTrue(any("not listed" in error for error in errors))

    def test_traversal_and_symlinked_exhibit_are_rejected(self) -> None:
        packet = json.loads(self.packet_path.read_text(encoding="utf-8"))
        packet["exhibits"][0]["path"] = "../outside.txt"
        self.packet_path.write_text(json.dumps(packet), encoding="utf-8")
        self.assertEqual(cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--strict"]), 2)

        packet = json.loads(self.packet_path.read_text(encoding="utf-8"))
        packet["exhibits"][0]["path"] = "link.txt"
        self.packet_path.write_text(json.dumps(packet), encoding="utf-8")
        link = self.exhibits_dir / "link.txt"
        try:
            os.symlink(self.exhibits_dir / "ex1.txt", link)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        self.assertEqual(cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--strict"]), 2)

    def test_manifest_rejects_duplicate_malformed_and_hidden_unlisted_files(self) -> None:
        self.assertEqual(cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir)]), 0)
        manifest = self.out_dir / "MANIFEST.sha256"
        lines = manifest.read_text(encoding="utf-8").splitlines()
        manifest.write_text("\n".join(lines + lines[:1]), encoding="utf-8")
        ok, errors = cli.verify_manifest(self.out_dir)
        self.assertFalse(ok)
        self.assertTrue(any("Duplicate manifest path" in error for error in errors))

        cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir)])
        (self.out_dir / ".hidden.tmp").write_bytes(b"hidden")
        ok, errors = cli.verify_manifest(self.out_dir)
        self.assertFalse(ok)
        self.assertTrue(any("not listed" in error for error in errors))

    def test_idempotent_reexport_produces_identical_manifest_and_files(self) -> None:
        args = ["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--format", "jsonl", "--format", "html"]
        self.assertEqual(cli.main(args), 0)
        first_files = {path.name: path.read_bytes() for path in self.out_dir.iterdir() if path.is_file()}
        self.assertEqual(cli.main(args), 0)
        second_files = {path.name: path.read_bytes() for path in self.out_dir.iterdir() if path.is_file()}
        self.assertEqual(first_files, second_files)

    def test_strict_mode_fails_digest_mismatch_and_missing_rationale(self) -> None:
        (self.exhibits_dir / "ex1.txt").write_bytes(b"corrupted")
        rc = cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--strict"])
        self.assertEqual(rc, 2)

        (self.exhibits_dir / "ex1.txt").write_bytes(b"EOB-2026-001 QPA disclosure excerpt")
        packet = json.loads(self.packet_path.read_text(encoding="utf-8"))
        packet["exhibits"][0].pop("rationale")
        self.packet_path.write_text(json.dumps(packet), encoding="utf-8")
        rc = cli.main(["export-bundle", "--packet", str(self.packet_path), "--exhibits-dir", str(self.exhibits_dir), "--out-dir", str(self.out_dir), "--strict"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
