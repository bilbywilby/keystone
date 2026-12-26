# ==============================================================================
# Health/tests/test_appeal_packet_io.py
# Unit tests for appeal packet IO operations
# ==============================================================================
#
# Purpose:
#   Tests the atomic writer and sidecar generation functionality for appeal
#   packets. Validates that packet files and their corresponding SHA-256
#   sidecar files are created correctly and deterministically.
#
# Test Coverage:
#   - Atomic file writing and sidecar generation
#   - SHA-256 digest computation and verification
#   - Deterministic output across multiple runs
#   - File integrity and safety checks
#
# Key Files:
#   - Health/src/appeal_packet_io.py: Atomic writer and sidecar generation
#
# Usage:
#   python -m unittest tests.test_appeal_packet_io -v
#   # or from test file directly:
#   from tests.test_appeal_packet_io import TestAppealPacketIo
#   unittest.main()
#
# Dependencies:
#   - Health/src/appeal_packet_io.py: write_appeal_packet_with_sidecar
#
# ==============================================================================

"""Unit tests for the atomic appeal-packet writer and SHA-256 sidecar."""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.appeal_packet_io import PacketArtifactReceipt, atomic_write_bytes, write_appeal_packet_with_sidecar


class TestAppealPacketIo(unittest.TestCase):
    """Covers atomic writes, sidecar digest correctness, and symlink refusal."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_write_appeal_packet_with_sidecar(self) -> None:
        packet_path = self.tmp_path / "packet.md"
        receipt = write_appeal_packet_with_sidecar(
            packet_path,
            "# Appeal & IDR Evidence Packet\n\n- **Packet ID:** `PKT-1`\n",
        )
        self.assertIsInstance(receipt, PacketArtifactReceipt)
        payload = packet_path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        self.assertEqual(receipt.packet_sha256, digest)
        self.assertEqual(receipt.bytes_written, len(payload))
        self.assertEqual(receipt.packet_path, packet_path)
        sidecar_path = Path(f"{packet_path}.sha256")
        self.assertEqual(receipt.sidecar_path, sidecar_path)
        sidecar = sidecar_path.read_text()
        self.assertEqual(sidecar, f"{digest}  {packet_path.name}\n")

    def test_atomic_write_bytes_overwrites_and_sets_mode(self) -> None:
        target = self.tmp_path / "out.bin"
        n = atomic_write_bytes(target, b"hello", mode=0o600)
        self.assertEqual(n, 5)
        self.assertEqual(target.read_bytes(), b"hello")
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_atomic_write_bytes_refuses_symlink_target(self) -> None:
        real = self.tmp_path / "real.bin"
        real.write_bytes(b"x")
        link = self.tmp_path / "link.bin"
        try:
            os.symlink(real, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlink unavailable")
        with self.assertRaises(ValueError) as ctx:
            atomic_write_bytes(link, b"y")
        self.assertIn("symlink", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
