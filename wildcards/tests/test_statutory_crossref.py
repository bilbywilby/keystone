import unittest

from wildcards.statutory_crossref import attach_hooks_to_flags, index_metadata, lookup_codes
from wildcards.wc_api import dispatch


class StatutoryCrossrefTests(unittest.TestCase):
    def test_metadata_loads(self):
        m = index_metadata()
        self.assertGreater(m["carc_count"], 0)
        self.assertGreater(m["pa_count"], 0)
        self.assertTrue(m["disclaimer"])

    def test_lookup_carc_returns_exact_hooks(self):
        out = lookup_codes(carc_codes=["97", "45"], rarc_codes=["N122"], cpt_codes=["99213"])
        cits = [h["citation"] for h in out["hooks"]]
        self.assertTrue(any("NCCI" in c for c in cits))
        self.assertTrue(any("45 C.F.R." in c for c in cits))
        self.assertTrue(any("Claims Processing Manual" in c for c in cits))
        # only code-matched hooks, not the whole catalog
        self.assertEqual(out["hook_count"], len(out["hooks"]))
        self.assertGreater(len(out["federal_catalog"]), 0)
        self.assertGreater(len(out["pa_catalog"]), 0)

    def test_attach_hooks_to_flags(self):
        flags = [{"flag": "UNBUNDLED_NCCI_PTP_DENIAL", "cpt": "97110", "adjustment_reasons": ["97"], "remark_codes": []}]
        enriched = attach_hooks_to_flags(flags)
        self.assertIn("statutory_hooks", enriched[0])
        self.assertTrue(enriched[0]["statutory_hooks"])

    def test_wc_api_dispatch(self):
        res = dispatch("statutory_crossref", {"carc_codes": ["97"], "cpt_codes": ["99213"]})["result"]
        self.assertGreater(res["hook_count"], 0)


if __name__ == "__main__":
    unittest.main()
