#!/usr/bin/env python3
"""Unit tests for scripts/validate_pa_snapshots.py."""

import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import unittest
from datetime import date


def _load_module():
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    module_path = repo_root / "scripts" / "validate_pa_snapshots.py"
    spec = importlib.util.spec_from_file_location("validate_pa_snapshots", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["validate_pa_snapshots"] = module
    spec.loader.exec_module(module)
    return module


vps = _load_module()


def _base_snapshot(**overrides):
    snap = {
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
        "source_urls": [
            {
                "url": "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-changes",
                "source_type": "STATE_AGENCY",
                "publisher": "PA DHS",
                "retrieved_at": "2026-12-26",
            }
        ],
        "parameters": {
            "retroactive_months_expansion": 1,
            "retroactive_months_other": 2,
        },
    }
    snap.update(overrides)
    return snap


class TestHoldHarmlessOverlap(unittest.TestCase):
    def test_valid_hold_harmless_window(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-hold-harmless-ok",
            rule_layer="OPERATIONAL_WINDOW",
            status="HOLD_HARMLESS",
            effective_date="2027-01-01",
            expiration_date="2027-06-30",
            enforcement_start_date="2027-07-01",
        )
        findings = vps.validate_snapshot(snap, "ok.json", date(2026, 12, 26), 180, set())
        self.assertEqual([f for f in findings if f.severity == "ERROR"], [])

    def test_hold_harmless_overlap_rejected(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-hold-harmless-overlap",
            rule_layer="OPERATIONAL_WINDOW",
            status="HOLD_HARMLESS",
            effective_date="2027-01-01",
            expiration_date="2027-07-01",
            enforcement_start_date="2027-07-01",
        )
        findings = vps.validate_snapshot(snap, "overlap.json", date(2026, 12, 26), 180, set())
        codes = [f.code for f in findings if f.severity == "ERROR"]
        self.assertIn("HOLD_HARMLESS_OVERLAP", codes)

    def test_hold_harmless_missing_dates_rejected(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-hold-harmless-missing",
            rule_layer="OPERATIONAL_WINDOW",
            status="HOLD_HARMLESS",
            expiration_date=None,
            enforcement_start_date=None,
        )
        findings = vps.validate_snapshot(snap, "missing.json", date(2026, 12, 26), 180, set())
        codes = [f.code for f in findings if f.severity == "ERROR"]
        self.assertIn("HOLD_HARMLESS_DATES_REQUIRED", codes)


class TestDomainAllowlist(unittest.TestCase):
    def test_disallowed_primary_domain_rejected(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-bad-domain",
            source_urls=[
                {
                    "url": "https://example.org/medicaid-rules",
                    "source_type": "STATE_AGENCY",
                    "publisher": "Unverified",
                    "retrieved_at": "2026-12-26",
                }
            ],
        )
        findings = vps.validate_snapshot(snap, "bad_domain.json", date(2026, 12, 26), 180, set())
        codes = [f.code for f in findings if f.severity == "ERROR"]
        self.assertIn("DISALLOWED_PRIMARY_DOMAIN", codes)

    def test_secondary_only_source_rejected(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-secondary-only",
            source_urls=[
                {
                    "url": "https://example.org/blog-summary",
                    "source_type": "SECONDARY_ANALYSIS",
                    "publisher": "Blog",
                    "retrieved_at": "2026-12-26",
                }
            ],
        )
        findings = vps.validate_snapshot(snap, "secondary.json", date(2026, 12, 26), 180, set())
        codes = [f.code for f in findings if f.severity == "ERROR"]
        self.assertIn("NO_PRIMARY_SOURCE", codes)


class TestDuplicateSnapshotIds(unittest.TestCase):
    def test_duplicate_snapshot_id_across_records_rejected(self) -> None:
        seen: set[str] = set()
        first = _base_snapshot(snapshot_id="ma-2027-dup-id")
        second = _base_snapshot(snapshot_id="ma-2027-dup-id")

        f1 = vps.validate_snapshot(first, "a.json", date(2026, 12, 26), 180, seen)
        f2 = vps.validate_snapshot(second, "b.json", date(2026, 12, 26), 180, seen)

        self.assertEqual([f for f in f1 if f.severity == "ERROR"], [])
        codes_b = [f.code for f in f2 if f.severity == "ERROR"]
        self.assertIn("DUPLICATE_SNAPSHOT_ID", codes_b)


class TestMedicaid2027RetroactiveGuardrails(unittest.TestCase):
    def test_expansion_and_other_retroactive_months_enforced_in_2027(self) -> None:
        snap = _base_snapshot(
            snapshot_id="ma-2027-retro-stale",
            effective_date="2027-01-01",
            parameters={
                "retroactive_months_expansion": 3,
                "retroactive_months_other": 3,
            },
        )
        findings = vps.validate_snapshot(snap, "retro.json", date(2026, 12, 26), 180, set())
        codes = {f.code for f in findings if f.severity == "ERROR"}
        self.assertIn("MA_RETRO_EXPANSION_MISMATCH", codes)
        self.assertIn("MA_RETRO_OTHER_MISMATCH", codes)

    def test_pid_exclusion_required_for_medicaid_and_chip(self) -> None:
        snap = _base_snapshot(
            program="CHIP",
            snapshot_id="chip-2027-pid-leak",
            escalation_venue={"excludes_pid_external_review": False},
        )
        findings = vps.validate_snapshot(snap, "chip.json", date(2026, 12, 26), 180, set())
        codes = [f.code for f in findings if f.severity == "ERROR"]
        self.assertIn("PID_EXCLUSION_REQUIRED", codes)


class TestCliAndSymlinkGuards(unittest.TestCase):
    def test_cli_rejects_symlinked_snapshot_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            real_file = tmp_path / "real.json"
            real_file.write_text(json.dumps(_base_snapshot()), encoding="utf-8")
            link_file = tmp_path / "link.json"
            os.symlink(real_file, link_file)

            rc = vps.main([str(link_file), "--as-of", "2026-12-26"])
            self.assertEqual(rc, 1)



class TestStaleFailFlags(unittest.TestCase):
    def test_fail_on_stale_promotes_warning(self):
        snap = _base_snapshot(status='ACTIVE', verified_date='2025-01-01')
        # simulate by running CLI so flag logic is exercised
        import tempfile, json, subprocess, sys, pathlib
        root = pathlib.Path(__file__).resolve().parents[2]
        script = root / 'scripts' / 'validate_pa_snapshots.py'
        with tempfile.TemporaryDirectory() as td:
            fp = pathlib.Path(td) / 's.json'
            fp.write_text(json.dumps(snap))
            p = subprocess.run([sys.executable, str(script), str(fp), '--as-of','2026-12-26','--max-age-days','30'], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0)
            obj = json.loads(p.stdout)
            self.assertTrue(any(f['code']=='STALE_VERIFICATION' and f['severity']=='WARN' for f in obj['findings']))
            p2 = subprocess.run([sys.executable, str(script), str(fp), '--as-of','2026-12-26','--max-age-days','30','--fail-on-stale'], capture_output=True, text=True)
            self.assertEqual(p2.returncode, 1)
            obj2 = json.loads(p2.stdout)
            self.assertFalse(obj2['valid'])

if __name__ == "__main__":
    unittest.main(verbosity=2)
