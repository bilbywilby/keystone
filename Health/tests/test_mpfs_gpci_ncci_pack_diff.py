import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "verify_mpfs_gpci_ncci_pack_diff.py"


def load_module():
    import sys
    name = "verify_mpfs_gpci_ncci_pack_diff"
    spec = importlib.util.spec_from_file_location(name, SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {SCRIPT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    prev = sys.modules.get(name)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        if prev is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = prev
        raise
    return mod


def write_pack(pack_dir: Path, mpfs_rows, gpci_rows, ncci_rows) -> None:
    pack_dir.mkdir(parents=True, exist_ok=True)
    payloads = {
        "mpfs.jsonl": mpfs_rows,
        "gpci.jsonl": gpci_rows,
        "ncci_ptp.jsonl": ncci_rows,
    }
    files_sha = {}
    for name, rows in payloads.items():
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
        target = pack_dir / name
        target.write_text(text, encoding="utf-8")
        files_sha[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest = {"version": 1, "files": files_sha}
    (pack_dir / "pack.manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")


SAMPLE_MPFS = [
    {
        "hcpcs_code": "99213",
        "modifier": "",
        "locality_or_ra": "RA1",
        "work_rvu": "1.30",
        "pe_rvu_nonfac": "0.95",
        "pe_rvu_fac": "0.60",
        "mp_rvu": "0.10",
        "conversion_factor": "32.3465",
        "status_indicator": "A",
    }
]
SAMPLE_GPCI = [
    {
        "rating_area_or_locality": "RA1",
        "effective_year": "2027",
        "work_gpci": "1.000",
        "pe_gpci": "0.985",
        "mp_gpci": "0.920",
    }
]
SAMPLE_NCCI = [
    {
        "col1_hcpcs": "99213",
        "col2_hcpcs": "81002",
        "effective_start": "20200101",
        "modifier_indicator": "1",
        "deletion_date": None,
    }
]


class PackDiffVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = load_module()

    def test_determinism_and_atomic_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            mpfs_rows = [
                {**SAMPLE_MPFS[0], "hcpcs_code": "99214"},
                SAMPLE_MPFS[0],
            ]
            write_pack(old_dir, mpfs_rows, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, mpfs_rows, SAMPLE_GPCI, SAMPLE_NCCI)

            out_a = base / "out" / "report_a.json"
            out_b = base / "out" / "report_b.json"
            gate = self.mod.GateConfig()

            rep_a = self.mod.run_verifier(old_dir, new_dir, out_a, gate)
            rep_b = self.mod.run_verifier(old_dir, new_dir, out_b, gate)

            self.assertTrue(rep_a["passed"])
            self.assertEqual(rep_a["diffs"], rep_b["diffs"])
            self.assertEqual(rep_a["violations"], rep_b["violations"])
            # report hash excludes ephemeral paths
            self.assertEqual(rep_a["report_sha256"], rep_b["report_sha256"])
            self.assertEqual(list(base.joinpath("out").glob(".*.tmp")), [])

    def test_manifest_tamper_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)

            (new_dir / "gpci.jsonl").write_text('{"rating_area_or_locality":"RA1"}\n', encoding="utf-8")

            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertIn("SHA-256 mismatch", str(ctx.exception))

    def test_rejects_float_and_bool_in_decimal_parser(self) -> None:
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.parse_decimal(1.30, "work_rvu")
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.parse_decimal(True, "work_rvu")

    def test_ncci_downgrade_and_allowlist_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)

            downgraded = [{**SAMPLE_NCCI[0], "modifier_indicator": "9"}]
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, downgraded)

            report = self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertFalse(report["passed"])
            self.assertEqual(report["violations"][0]["code"], "NCCI_DOWNGRADE")

            allow_path = base / "allowlist.json"
            allow_path.write_text(
                json.dumps({"allowed_violations": ["NCCI_DOWNGRADE:99213|81002|20200101"]}),
                encoding="utf-8",
            )
            allowed_report = self.mod.run_verifier(
                old_dir, new_dir, base / "report_allowed.json", self.mod.GateConfig(), allow_path
            )
            self.assertTrue(allowed_report["passed"])

    def test_symlink_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)

            target = base / "outside.jsonl"
            target.write_text("{}\n", encoding="utf-8")
            link = new_dir / "mpfs.jsonl"
            link.unlink()
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("Symlinks not supported in this environment")

            with self.assertRaises(self.mod.PackDiffError):
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())

    def test_missing_required_table_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            # remove required table but keep manifest stale -> mismatch or missing
            (new_dir / "ncci_ptp.jsonl").unlink()
            with self.assertRaises(self.mod.PackDiffError):
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())

    def test_invalid_hcpcs_rejected(self) -> None:
        bad = [{**SAMPLE_MPFS[0], "hcpcs_code": "BAD"}]
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.index_mpfs(bad)

    def test_gpci_out_of_bounds_rejected(self) -> None:
        bad = [{**SAMPLE_GPCI[0], "work_gpci": "3.00"}]
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.index_gpci(bad)

    def test_negative_rvu_rejected(self) -> None:
        bad = [{**SAMPLE_MPFS[0], "work_rvu": "-1.0"}]
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.index_mpfs(bad)

    def test_nan_decimal_rejected(self) -> None:
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.parse_decimal("NaN", "work_rvu")
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.parse_decimal("Infinity", "work_rvu")

    def test_duplicate_key_rejected(self) -> None:
        dup = [SAMPLE_MPFS[0], {**SAMPLE_MPFS[0]}]
        with self.assertRaises(self.mod.PackDiffError):
            self.mod.index_mpfs(dup)

    def test_unlisted_file_in_pack_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            (new_dir / "extra.jsonl").write_text('{"x":1}\n', encoding="utf-8")
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertIn("Unlisted files", str(ctx.exception))

    def test_cli_exit_codes_and_atomic_output(self) -> None:
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            out = base / "report.json"
            proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--old", str(old_dir), "--new", str(new_dir), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.exists())
            # violation -> exit 1
            bad_new = base / "bad_new"
            write_pack(bad_new, SAMPLE_MPFS, SAMPLE_GPCI, [{**SAMPLE_NCCI[0], "modifier_indicator": "9"}])
            out2 = base / "report2.json"
            proc2 = subprocess.run([sys.executable, str(SCRIPT_PATH), "--old", str(old_dir), "--new", str(bad_new), "--out", str(out2)], capture_output=True, text=True)
            self.assertEqual(proc2.returncode, 1, proc2.stdout + proc2.stderr)
            # manifest tamper -> exit 2
            tampered = base / "tampered"
            write_pack(tampered, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            (tampered / "gpci.jsonl").write_text('{"bad":1}\n', encoding='utf-8')
            out3 = base / "report3.json"
            proc3 = subprocess.run([sys.executable, str(SCRIPT_PATH), "--old", str(old_dir), "--new", str(tampered), "--out", str(out3)], capture_output=True, text=True)
            self.assertEqual(proc3.returncode, 2, proc3.stdout + proc3.stderr)
            self.assertIn("SHA-256 mismatch", proc3.stderr)

    def test_malformed_jsonl_reports_line_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            # corrupt mpfs with invalid JSON on line 2 (after a blank line)
            (new_dir / "mpfs.jsonl").write_text(json.dumps(SAMPLE_MPFS[0], sort_keys=True) + "\n\n{bad json\n", encoding="utf-8")
            # update manifest to match corrupted bytes so gate reaches parser
            manifest = json.loads((new_dir / "pack.manifest.json").read_text(encoding="utf-8"))
            manifest["files"]["mpfs.jsonl"] = hashlib.sha256((new_dir / "mpfs.jsonl").read_bytes()).hexdigest()
            (new_dir / "pack.manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertIn("Invalid JSON", str(ctx.exception))
            self.assertIn(":3", str(ctx.exception))

    def test_duplicate_json_key_and_bom_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            # duplicate key
            dup = '{"hcpcs_code":"99213","hcpcs_code":"99213","modifier":"","locality_or_ra":"RA1","work_rvu":"1.30","pe_rvu_nonfac":"0.95","pe_rvu_fac":"0.60","mp_rvu":"0.10","conversion_factor":"32.3465","status_indicator":"A"}\n'
            (new_dir / "mpfs.jsonl").write_text(dup, encoding="utf-8")
            manifest = json.loads((new_dir / "pack.manifest.json").read_text(encoding="utf-8"))
            manifest["files"]["mpfs.jsonl"] = hashlib.sha256((new_dir / "mpfs.jsonl").read_bytes()).hexdigest()
            (new_dir / "pack.manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertIn("Duplicate JSON key", str(ctx.exception))
            # BOM
            bom_dir = base / "bom"
            write_pack(bom_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            (bom_dir / "mpfs.jsonl").write_bytes(b"\xef\xbb\xbf" + (bom_dir / "mpfs.jsonl").read_bytes())
            manifest = json.loads((bom_dir / "pack.manifest.json").read_text(encoding="utf-8"))
            manifest["files"]["mpfs.jsonl"] = hashlib.sha256((bom_dir / "mpfs.jsonl").read_bytes()).hexdigest()
            (bom_dir / "pack.manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, bom_dir, base / "report2.json", self.mod.GateConfig())
            self.assertIn("BOM", str(ctx.exception))

    def test_stdlib_only_and_compiles(self) -> None:
        import ast, py_compile, sys
        src = SCRIPT_PATH.read_text(encoding="utf-8")
        tree = ast.parse(src)
        stdlib = set(getattr(sys, "stdlib_module_names", set()))
        allowed_prefixes = {"__future__"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if stdlib and top not in stdlib and top not in allowed_prefixes:
                        self.fail(f"non-stdlib import: {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top = node.module.split(".")[0]
                    if stdlib and top not in stdlib and top not in allowed_prefixes:
                        self.fail(f"non-stdlib import: {node.module}")
        py_compile.compile(str(SCRIPT_PATH), doraise=True)

    def test_integrity_error_precedes_gate_violation_exit_2(self) -> None:
        # Corrupt digest AND a would-be NCCI downgrade: must return exit 2 (integrity), not 1.
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            # introduce a gate violation (downgrade) but also tamper bytes after manifest
            downgraded = [{**SAMPLE_NCCI[0], "modifier_indicator": "9"}]
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, downgraded)
            (new_dir / "gpci.jsonl").write_text('{"corrupt":true}\n', encoding="utf-8")
            out = base / "report.json"
            proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--old", str(old_dir), "--new", str(new_dir), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("SHA-256 mismatch", proc.stderr)
            self.assertFalse(out.exists())
            self.assertEqual(list(base.glob(".*report.json*.tmp")), [])

    def test_symlinked_output_target_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            real = base / "real.json"
            real.write_text("x", encoding="utf-8")
            out = base / "report.json"
            try:
                out.symlink_to(real)
            except OSError:
                self.skipTest("Symlinks not supported in this environment")
            with self.assertRaises(self.mod.PackDiffError):
                self.mod.run_verifier(old_dir, new_dir, out, self.mod.GateConfig())
            self.assertEqual(real.read_text(encoding="utf-8"), "x")

    def test_manifest_duplicate_key_and_directory_output_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_dir = base / "old"
            new_dir = base / "new"
            write_pack(old_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            # duplicate key in manifest
            (new_dir / "pack.manifest.json").write_text('{"files":{},"files":{},"version":1}\n', encoding="utf-8")
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, base / "report.json", self.mod.GateConfig())
            self.assertIn("Duplicate JSON key", str(ctx.exception))
            # directory as output
            write_pack(new_dir, SAMPLE_MPFS, SAMPLE_GPCI, SAMPLE_NCCI)
            out_dir = base / "outdir"
            out_dir.mkdir()
            with self.assertRaises(self.mod.PackDiffError) as ctx:
                self.mod.run_verifier(old_dir, new_dir, out_dir, self.mod.GateConfig())
            self.assertIn("directory", str(ctx.exception).lower())


if __name__ == "__main__":
    unittest.main()
