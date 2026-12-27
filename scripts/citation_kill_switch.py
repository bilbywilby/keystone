#!/usr/bin/env python3
"""Citation kill switch CLI (stdlib-only, no network, no PHI).

Purpose:
  Check every tracked external source in citation_dependency_map.json against
  source_digests.json.  When a source is withdrawn (missing artifact / not in
  digest manifest) or changed (SHA-256 digest mismatch), every rule, deadline,
  form, and letter that depends on it is BLOCKED.

  Exit codes:
    0 = all sources active, no dependents blocked
    1 = one or more sources blocked / dependents blocked (CI gate failure)
    2 = usage or manifest error

Use case (CI gate / pre-commit):
  python3 scripts/citation_kill_switch.py

Output:
  JSON report with source statuses and a list of blocked dependents.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEP_MAP = ROOT / "Health" / "resources" / "citation_dependency_map.json"
DEFAULT_DIGESTS = ROOT / "briefings" / "pa-health-public" / "source_digests.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Citation kill switch: block dependents of withdrawn/changed sources.")
    ap.add_argument("--dep-map", default=str(DEFAULT_DEP_MAP), help="citation_dependency_map.json path")
    ap.add_argument("--digests", default=str(DEFAULT_DIGESTS), help="source_digests.json path")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON report")
    ap.add_argument("--fail-on-blocked", action="store_true", default=True, help="exit 1 when any dependent is blocked")
    ap.add_argument("--no-fail-on-blocked", action="store_false", dest="fail_on_blocked", help="exit 0 even when dependents are blocked")
    args = ap.parse_args(argv)

    # Lazy import of the registry library so this script stays a thin CLI.
    sys.path.insert(0, str(ROOT / "Health" / "src"))
    from citation_registry import CitationRegistry, SourceStatus  # noqa: E402

    dep_map = Path(args.dep_map)
    digests = Path(args.digests)

    if not dep_map.is_file():
        print(json.dumps({"ok": False, "error": f"dependency map not found: {dep_map}"}, indent=2))
        return 2
    if not digests.is_file():
        print(json.dumps({"ok": False, "error": f"source digests not found: {digests}"}, indent=2))
        return 2

    reg = CitationRegistry(ROOT)
    reg.load_dependency_map(dep_map)
    reg.load_source_digests(digests)
    report = reg.report()

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Citation Kill Switch Report")
        print(f"  sources_checked : {report['sources_checked']}")
        print(f"  sources_active  : {report['sources_active']}")
        print(f"  sources_blocked : {report['sources_blocked']}")
        print(f"  dependents_blocked: {report['dependents_blocked']}")
        print(f"  overall_status  : {report['overall_status']}")
        print()
        if report["sources_blocked"]:
            print("BLOCKED SOURCES:")
            for sid, rec in sorted(report["sources"].items()):
                if rec["status"] != "active":
                    print(f"  - [{rec['status']}] {sid}")
                    print(f"      {rec['message']}")
            print()
        if report["blocked_dependents"]:
            print("BLOCKED DEPENDENTS (fail-closed):")
            for b in report["blocked_dependents"]:
                print(f"  - {b['dep_type']}:{b['dep_id']}  ({b['role']})")
                print(f"      citation: {b['citation']}")
                print(f"      blocked by: {b['reason']}")
                print()

    if args.fail_on_blocked and (report["sources_blocked"] > 0 or report["dependents_blocked"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
