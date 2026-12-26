# ==============================================================================
# Health/tests/test_resolve_exhibit_digest.py
# Tests for resolve_exhibit_digest path containment and symlink/O_NOFOLLOW safety
# ------------------------------------------------------------------------------
# Purpose:
#   Verifies exhibit digest resolution refuses unsafe paths and computes the
#   expected SHA-256 for valid in-root exhibit files.
#
# Coverage:
#   - Accepts a regular file under base_dir and returns correct SHA-256
#   - Refuses symlinked exhibit paths (path traversal / symlink escape guard)
#   - Refuses ".." traversal segments
#   - Refuses paths outside base_dir
#   - Handles O_NOFOLLOW behavior (platform-dependent fallback where applicable)
#
# Run:
#   python3 -m unittest Health.tests.test_resolve_exhibit_digest -v
#   # from Health/:
#   python3 -m unittest tests.test_resolve_exhibit_digest -v
# ==============================================================================
"""Unit tests for resolve_exhibit_digest path containment, symlinks, and O_NOFOLLOW fallback."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.appeal_idr_packet import resolve_exhibit_digest


class TestResolveExhibitDigestHardening(unittest.TestCase):
    """Covers traversal rejection, symlink checks, dangling links, and O_NOFOLLOW fallback."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.root = self.tmp_path / "exhibits"
        self.outside = self.tmp_path / "outside"
        self.root.mkdir()
        self.outside.mkdir()

        self.valid_file = self.root / "eob.pdf"
        self.valid_bytes = b"%PDF-1.4 valid exhibit"
        self.valid_file.write_bytes(self.valid_bytes)

        self.secret_file = self.outside / "secret.txt"
        self.secret_file.write_bytes(b"outside-secret")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _try_symlink(self, target: Path, link: Path) -> None:
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation unavailable in this environment: {exc}")

    def test_rejects_parent_traversal_with_base_dir(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            resolve_exhibit_digest(
                exhibit_id="EX-TRAV",
                sha256_digest=None,
                data=None,
                path=Path("../outside/secret.txt"),
                base_dir=self.root,
            )
        msg = str(ctx.exception).lower()
        self.assertTrue("traversal" in msg or "escapes" in msg, msg)

    def test_rejects_internal_symlink_to_external_file(self) -> None:
        link_path = self.root / "escape.pdf"
        self._try_symlink(self.secret_file, link_path)

        with self.assertRaises(ValueError) as ctx:
            resolve_exhibit_digest(
                exhibit_id="EX-LINK-EXT",
                sha256_digest=None,
                data=None,
                path=Path("escape.pdf"),
                base_dir=self.root,
            )
        self.assertIn("symlink", str(ctx.exception).lower())

    def test_rejects_dangling_symlink(self) -> None:
        missing_target = self.root / "does_not_exist.pdf"
        dangling_link = self.root / "dangling.pdf"
        self._try_symlink(missing_target, dangling_link)

        with self.assertRaises(ValueError) as ctx:
            resolve_exhibit_digest(
                exhibit_id="EX-DANGLING",
                sha256_digest=None,
                data=None,
                path=Path("dangling.pdf"),
                base_dir=self.root,
            )
        msg = str(ctx.exception).lower()
        self.assertTrue("symlink" in msg or "does_not_exist" in msg or "no such file" in msg, msg)

    def test_o_nofollow_fallback_hashes_regular_file(self) -> None:
        expected = hashlib.sha256(self.valid_bytes).hexdigest()
        real_open = os.open
        seen_flags: list[int] = []

        def recording_open(path, flags, *args, **kwargs):
            seen_flags.append(flags)
            return real_open(path, flags, *args, **kwargs)

        with (
            mock.patch.object(os, "O_NOFOLLOW", 0, create=True),
            mock.patch("os.open", side_effect=recording_open),
        ):
            digest = resolve_exhibit_digest(
                exhibit_id="EX-NOFOLLOW-FALLBACK",
                sha256_digest=None,
                data=None,
                path=Path("eob.pdf"),
                base_dir=self.root,
            )

        self.assertEqual(digest, expected)
        self.assertTrue(seen_flags)
        self.assertEqual(seen_flags[-1] & os.O_RDONLY, os.O_RDONLY)

    def test_valid_file_under_base_dir_resolves(self) -> None:
        digest = resolve_exhibit_digest(
            exhibit_id="EX-OK",
            sha256_digest=None,
            data=None,
            path=Path("eob.pdf"),
            base_dir=self.root,
        )
        self.assertEqual(digest, hashlib.sha256(self.valid_bytes).hexdigest())

    def test_rejects_absolute_path_outside_base_dir(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            resolve_exhibit_digest(
                exhibit_id="EX-OUT",
                sha256_digest=None,
                data=None,
                path=self.secret_file,
                base_dir=self.root,
            )
        self.assertIn("escapes", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
