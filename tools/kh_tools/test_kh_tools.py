import hashlib, os, shutil, subprocess, sys, tempfile, unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kh_deadlines as kd
import kh_verify as kv


def sh(root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
         "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        cwd=root, check=True, capture_output=True,
    )


def h(b):
    return hashlib.sha256(b).hexdigest()


class Manifest(unittest.TestCase):
    def repo(self, manifest, files):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        sh(d, "init", "-q")
        for name, data in {**files, "MANIFEST.sha256": manifest.encode()}.items():
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        sh(d, "add", "-A")
        sh(d, "commit", "-qm", "t")
        return d

    def test_pass(self):
        d = self.repo(f"{h(b'x\n')}  ./a\n", {"a": b"x\n"})
        self.assertEqual(kv.check_manifest(d)["status"], "PASS")

    def test_ignored_fixture_listed_but_not_committed(self):
        d = self.repo(
            f"{h(b'x')}  a\n{h(b'y')}  data.json\n",
            {"a": b"x", ".gitignore": b"data.json\n", "data.json": b"y"},
        )
        r = kv.check_manifest(d)
        self.assertEqual((r["status"], r["not_committed"]), ("FAIL", ["data.json"]))

    def test_crlf_is_named(self):
        d = self.repo(f"{h(b'x\r\n')}  a\n", {"a": b"x\n"})
        self.assertEqual(kv.check_manifest(d)["mismatch"], ["a (line endings only)"])

    def test_empty_manifest_fails(self):
        self.assertEqual(kv.check_manifest(self.repo("", {"a": b"x"}))["status"], "FAIL")

    def test_only_missing_entries_skips_batch_call(self):
        d = self.repo(f"{h(b'y')}  missing.txt\n", {"a": b"x"})
        r = kv.check_manifest(d)
        self.assertEqual((r["status"], r["checked"], r["not_committed"]), ("FAIL", 0, ["missing.txt"]))


def row(i, name, status="completed", conclusion="success"):
    return {"databaseId": i, "workflowName": name, "event": "push",
            "status": status, "conclusion": conclusion}


class Verdict(unittest.TestCase):
    def test_states(self):
        self.assertEqual(kv.judge([])["status"], "INCOMPLETE")
        self.assertEqual(kv.judge([row(1, "a", conclusion="skipped")])["status"], "INCOMPLETE")
        self.assertEqual(kv.judge([row(1, "a")], ["b"])["status"], "INCOMPLETE")
        self.assertEqual(kv.judge([row(1, "a"), row(2, "b", "in_progress", "")])["status"], "PENDING")
        self.assertEqual(kv.judge([row(1, "a", conclusion="cancelled")])["status"], "FAIL")
        self.assertEqual(kv.judge([row(1, "a", conclusion="failure"), row(2, "a")])["status"], "PASS")

    def test_slug(self):
        for url in ("git@github.com:o/r.git", "https://github.com/o/r"):
            self.assertEqual(kv.slug_of(url), "o/r")


class Deadlines(unittest.TestCase):
    today = date(2027, 1, 1)

    def test_windows(self):
        r = kd.deadline("internal_appeal", date(2026, 7, 5), self.today)
        self.assertEqual((r["deadline"], r["days_left"], r["status"]), ("2027-01-01", 0, "OPEN"))
        r = kd.deadline("internal_appeal", date(2026, 7, 4), self.today)
        self.assertEqual(r["status"], "PASSED")
        self.assertEqual(kd.add_months(date(2026, 10, 31), 4), date(2027, 2, 28))

    def test_unknowns_and_staleness(self):
        self.assertEqual(kd.deadline("ppdr", None, self.today)["status"], "UNABLE_TO_ASSESS")
        self.assertEqual(kd.deadline("ppdr", date(2027, 2, 1), self.today)["status"], "UNABLE_TO_ASSESS")
        r = kd.deadline("ppdr", date(2027, 7, 1), date(2027, 7, 2))
        self.assertEqual((r["status"], r["rule_stale"]), ("RULE_NEEDS_REVIEW", True))
        r_past = kd.deadline("ppdr", date(2026, 1, 1), date(2027, 7, 2))
        self.assertEqual((r_past["status"], r_past["rule_stale"]), ("PASSED", True))

    def test_ppdr_threshold(self):
        d = date(2026, 12, 1)
        self.assertEqual(kd.ppdr(d, "100.00", "500.00", True, self.today)["status"], "OPEN")
        self.assertEqual(kd.ppdr(d, "100.00", "499.99", True, self.today)["status"], "NOT_ELIGIBLE")
        self.assertEqual(kd.ppdr(d, "100", "900", False, self.today)["status"], "NOT_ELIGIBLE")
        for bad in (None, "abc", "NaN", "-1"):
            self.assertEqual(kd.ppdr(d, bad, "900", True, self.today)["status"], "UNABLE_TO_ASSESS")


if __name__ == "__main__":
    unittest.main()
