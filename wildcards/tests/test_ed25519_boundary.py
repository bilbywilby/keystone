import unittest

from wildcards.ed25519_boundary import verify_ed25519_signature


class TestEd25519Boundary(unittest.TestCase):
    def test_invalid_inputs_fail_closed(self):
        r = verify_ed25519_signature(public_key_bytes=b"short", message=b"m", signature=b"x" * 64)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "INVALID_PUBLIC_KEY")

    def test_no_backend_or_invalid_signature(self):
        # With a syntactically valid shape but bogus signature, result must be fail-closed.
        r = verify_ed25519_signature(public_key_bytes=b"\x01" * 32, message=b"hello", signature=b"\x00" * 64)
        self.assertFalse(r["ok"])
        self.assertIn(r["reason"], {"UNSUPPORTED_VERIFIER", "SIGNATURE_INVALID"})


if __name__ == "__main__":
    unittest.main()
