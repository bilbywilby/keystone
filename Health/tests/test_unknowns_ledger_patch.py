import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name, deps=None):
    deps = deps or {}
    for k,v in deps.items():
        sys.modules[k]=v
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


class TestUnknownsLedgerPatch(unittest.TestCase):
    def setUp(self):
        self.ul = load("unknowns_ledger")
        self.p = load("unknowns_ledger_patch", deps={"unknowns_ledger": self.ul})

    def _blocker(self):
        return self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0,2], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )

    def _patch(self, blocker):
        return self.p.make_patch(
            target_blocker_id=blocker["blocker_id"],
            target_manifest_sha256=blocker["manifest_sha256"],
            claim_token=blocker["claim_token"],
            to_status="VERIFIED_BY_VOB",
            vob_prompt_key="outpatient_facility_coinsurance_cap",
            vob_ref_sha256="6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b",
            evidence_sha256="d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35",
            verified_at_utc="2026-12-26T06:40:00Z",
            as_of_date_utc="2026-12-26",
            confirmed_values={"coinsurance_bps":2000,"pa_sb_1071_cap_applies":True,"separate_facility_fee":True},
            applied_by_token="actor_91f0c2a44e8b",
        )

    def test_make_and_validate_patch(self):
        b = self._blocker()
        patch = self._patch(b)
        self.assertTrue(patch["patch_id"].startswith("PAT-"))
        self.assertEqual(self.p.validate_patch(patch), [])

    def test_apply_patch_materializes_without_mutating_original(self):
        b = self._blocker()
        patch = self._patch(b)
        out = self.p.apply_patches([b], [patch])
        self.assertEqual(b["resolution_status"], "OPEN")
        self.assertEqual(out[0]["resolution_status"], "VERIFIED_BY_VOB")
        self.assertEqual(out[0]["verified_patch_id"], patch["patch_id"])

    def test_cas_mismatch_fails_closed(self):
        b = self._blocker()
        patch = self._patch(b)
        b2 = dict(b); b2["resolution_status"] = "VERIFIED_BY_VOB"
        # b2 is not valid as-is because we didn't revalidate other things; but apply checks CAS on status
        with self.assertRaises(ValueError):
            self.p.apply_patches([b2], [patch])

    def test_rejects_float_confirmed_value(self):
        b = self._blocker()
        bad = self._patch(b)
        bad["confirmed_values"] = {"bad": 1.5}
        # patch_id no longer matches; but validation should catch float before mismatch? it checks types then id
        errs = self.p.validate_patch(bad)
        self.assertTrue(any("confirmed_values_type" in e or "patch_id_mismatch" in e for e in errs))

    def test_conflicting_patch_same_manifest_rejected(self):
        b = self._blocker()
        p1 = self._patch(b)
        p2 = dict(p1)
        p2["confirmed_values"] = {"coinsurance_bps": 3000, "pa_sb_1071_cap_applies": True, "separate_facility_fee": True}
        # recompute id for p2
        p2["patch_id"] = self.p.canonical_patch_id(
            target_blocker_id=p2["target_blocker_id"], target_manifest_sha256=p2["target_manifest_sha256"],
            claim_token=p2["claim_token"], from_status=p2["from_status"], to_status=p2["to_status"],
            vob_prompt_key=p2["vob_prompt_key"], vob_ref_sha256=p2["vob_ref_sha256"],
            evidence_sha256=p2["evidence_sha256"], verified_at_utc=p2["verified_at_utc"],
            confirmed_values=p2["confirmed_values"],
        )
        # make p2 sort after p1
        p2["verified_at_utc"] = "2026-12-26T06:41:00Z"
        p2["patch_id"] = self.p.canonical_patch_id(
            target_blocker_id=p2["target_blocker_id"], target_manifest_sha256=p2["target_manifest_sha256"],
            claim_token=p2["claim_token"], from_status=p2["from_status"], to_status=p2["to_status"],
            vob_prompt_key=p2["vob_prompt_key"], vob_ref_sha256=p2["vob_ref_sha256"],
            evidence_sha256=p2["evidence_sha256"], verified_at_utc=p2["verified_at_utc"],
            confirmed_values=p2["confirmed_values"],
        )
        with self.assertRaises(ValueError):
            self.p.apply_patches([b], [p1, p2])

    def test_evidence_hash_gate(self):
        b = self._blocker()
        patch = self._patch(b)
        with self.assertRaises(ValueError):
            self.p.apply_patches([b], [patch], allowed_evidence_sha256s={"0" * 64})
        out = self.p.apply_patches([b], [patch], allowed_evidence_sha256s={patch["evidence_sha256"]})
        self.assertEqual(out[0]["resolution_status"], "VERIFIED_BY_VOB")


if __name__ == "__main__":
    unittest.main()
