import sys
import unittest

from wildcards.ed25519_boundary import verify_ed25519_signature_external, verify_ed25519_signature_with_manifest


class TestEd25519External(unittest.TestCase):
    def test_missing_placeholders_fail_closed(self):
        r = verify_ed25519_signature_external(public_key_bytes=b"\x01"*32, message=b"m", signature=b"\x00"*64, verifier_cmd=["echo", "hi"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "VERIFIER_CMD_MISSING_PLACEHOLDERS")

    def test_external_command_exit_0_verifies(self):
        cmd = [sys.executable, "-c", "import sys; sys.exit(0)", "{pubkey}", "{message}", "{signature}"]
        r = verify_ed25519_signature_external(public_key_bytes=b"\x01"*32, message=b"m", signature=b"\x00"*64, verifier_cmd=cmd)
        self.assertTrue(r["ok"])

    def test_external_command_nonzero_fails_closed(self):
        cmd = [sys.executable, "-c", "import sys; sys.exit(2)", "{pubkey}", "{message}", "{signature}"]
        r = verify_ed25519_signature_external(public_key_bytes=b"\x01"*32, message=b"m", signature=b"\x00"*64, verifier_cmd=cmd)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "SIGNATURE_INVALID")

    def test_manifest_routes_to_external(self):
        cmd = [sys.executable, "-c", "import sys; sys.exit(0)", "{pubkey}", "{message}", "{signature}"]
        r = verify_ed25519_signature_with_manifest(public_key_bytes=b"\x01"*32, message=b"m", signature=b"\x00"*64, manifest={"ed25519_verifier_cmd": cmd})
        self.assertTrue(r["ok"])


if __name__ == "__main__":
    unittest.main()
