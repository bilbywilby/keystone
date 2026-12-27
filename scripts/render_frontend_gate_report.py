#!/usr/bin/env python3
"""Render Frontend Checklist gate as SARIF v2.1.0 and Markdown (stdlib-only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"


def level(priority: str) -> str:
    if priority in {"critical", "high"}:
        return "error"
    if priority == "medium":
        return "warning"
    return "note"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default="docs/frontend_checklist_gate.json")
    ap.add_argument("--sarif-out", default="")
    ap.add_argument("--md-out", default="")
    args = ap.parse_args(argv)

    gate = json.loads(Path(args.gate).read_text(encoding="utf-8"))
    rules = gate.get("rules", [])
    results = []
    rule_defs = []
    seen = set()
    counts = {"pass": 0, "n_a": 0, "fail": 0, "open": 0, "waived": 0}
    for r in rules:
        rid = str(r.get("id"))
        status = str(r.get("status"))
        prio = str(r.get("priority"))
        counts[status] = counts.get(status, 0) + 1
        if rid not in seen:
            rule_defs.append({
                "id": rid,
                "shortDescription": {"text": rid},
                "defaultConfiguration": {"level": level(prio)},
                "properties": {"priority": prio},
            })
            seen.add(rid)
        if status in {"fail", "open", "waived"}:
            res = {
                "ruleId": rid,
                "level": level(prio),
                "message": {"text": f"{rid} is {status} ({prio})"},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": "docs/frontend_checklist_gate.json"}}}],
                "properties": {"status": status, "priority": prio},
            }
            if status == "waived":
                res["suppressions"] = [{"kind": "external", "justification": str(r.get("justification") or "waived")}]
            results.append(res)

    sarif = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "frontend-checklist-gate", "version": "1.0.0", "informationUri": gate.get("source", "https://frontendchecklist.io/rules"), "rules": rule_defs}},
            "results": results,
        }],
    }

    verdict = "FAIL" if counts.get("fail", 0) or counts.get("open", 0) else "PASS"
    md = []
    md.append("<!-- frontend-checklist-gate-report -->")
    md.append(f"### Front-End Checklist Gate: `{verdict}`")
    md.append("")
    md.append("| Metric | Count |")
    md.append("| :--- | ---: |")
    md.append(f"| Rules | {len(rules)} |")
    for k in ["pass", "n_a", "waived", "open", "fail"]:
        md.append(f"| {k} | {counts.get(k,0)} |")
    md.append("")
    if results:
        md.append("| Rule | Priority | Status |")
        md.append("| :--- | :--- | :--- |")
        for r in rules:
            if r.get("status") in {"fail", "open", "waived"}:
                md.append(f"| `{r.get('id')}` | {r.get('priority')} | {r.get('status')} |")
        md.append("")
    md_text = "\n".join(md) + "\n"
    sarif_text = json.dumps(sarif, indent=2, ensure_ascii=False) + "\n"

    if args.sarif_out:
        Path(args.sarif_out).write_text(sarif_text, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md_text, encoding="utf-8")
    print(json.dumps({"ok": verdict == "PASS", "verdict": verdict, "counts": counts, "sarif_results": len(results)}, ensure_ascii=False))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
