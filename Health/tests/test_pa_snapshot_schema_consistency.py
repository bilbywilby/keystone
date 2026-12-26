import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "briefings" / "pa-health-public" / "pa_health_snapshot.schema.json"
VALIDATOR = ROOT / "scripts" / "validate_pa_snapshots.py"


def _base():
    return {
        "schema_version": "1.0.0",
        "snapshot_id": "ma-2027-retro-guardrail",
        "program": "MEDICAID_MA",
        "rule_layer": "MUTABLE_THRESHOLD",
        "title": "PA Medicaid 2027 Retroactive Window Guardrail",
        "jurisdiction": "JOINT_FED_PA",
        "effective_date": "2027-01-01",
        "enforcement_start_date": None,
        "expiration_date": None,
        "status": "ACTIVE",
        "verified_date": "2026-12-26",
        "authority_citation": "P.L. 119-21; PA DHS Medicaid Changes",
        "source_urls": [{"url": "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-changes", "source_type": "STATE_AGENCY", "publisher": "PA DHS", "retrieved_at": "2026-12-26"}],
        "parameters": {"retroactive_months_expansion": 1, "retroactive_months_other": 2},
    }


class TestPaSnapshotSchemaConsistency(unittest.TestCase):
    def test_schema_file_is_canonical_and_matches_expected_constraints(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0.0")
        self.assertEqual(set(schema["required"]), {"schema_version","snapshot_id","program","rule_layer","title","jurisdiction","effective_date","status","verified_date","authority_citation","source_urls","parameters"})
        self.assertEqual(set(schema["properties"]["program"]["enum"]), {"MEDICAID_MA","CHIP","MEDICARE","PENNIE"})
        self.assertEqual(set(schema["properties"]["status"]["enum"]), {"PROPOSED","FINALIZED","ACTIVE","HOLD_HARMLESS","SUPERSEDED","EXPIRED"})
        self.assertEqual(set(schema["properties"]["rule_layer"]["enum"]), {"STATUTORY_AUTHORITY","MUTABLE_THRESHOLD","OPERATIONAL_WINDOW"})
        self.assertEqual(schema["properties"]["source_urls"]["minItems"], 1)

    def test_validator_rejects_schema_const_and_enum_violations(self):
        bad = _base()
        bad["schema_version"] = "9.9.9"
        bad["program"] = "NOT_A_PROGRAM"
        p = subprocess.run([sys.executable, str(VALIDATOR), "--as-of","2026-12-26","-","/dev/null"], input="", capture_output=True, text=True)
        # validate via temp file
        import tempfile, os
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td)/"bad.json"
            fp.write_text(json.dumps(bad))
            p = subprocess.run([sys.executable, str(VALIDATOR), str(fp), "--as-of","2026-12-26"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        obj = json.loads(p.stdout)
        codes = {f["code"] for f in obj["findings"]}
        self.assertIn("SCHEMA_CONST", codes)
        self.assertIn("SCHEMA_ENUM", codes)

    def test_validator_accepts_schema_valid_record(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td)/"ok.json"
            fp.write_text(json.dumps(_base()))
            p = subprocess.run([sys.executable, str(VALIDATOR), str(fp), "--as-of","2026-12-26"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        obj = json.loads(p.stdout)
        self.assertTrue(obj["valid"])


if __name__ == "__main__":
    unittest.main()
