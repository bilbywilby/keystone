#!/usr/bin/env python3
"""Lint a generated letter for placeholders/promise language/citation issues (stdlib-only)."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

PROMISES = [
    r'\bguarantee\b',
    r'\bwill (?:definitely|certainly) win\b',
    r'\bpromise\b',
    r'\b100% (?:success|guaranteed)\b',
]
PLACEHOLDERS = [r'\[INSERT[^\]]*\]', r'\bTODO\b', r'<FILL', r'\{\{[^}]+\}\}']
CITATION_RE = re.compile(r'\[(?:REF|EVID|DOC):[A-Z0-9._-]+\]|\(see:\s*[^\)]+\)', re.IGNORECASE)

def _load_carc_ref_hints():
    hints = {"CO-45":["REF-EOB"], "CO-16":["REF-EOB"], "PR-1":["REF-EOB"]}
    p = Path(__file__).resolve().parents[1] / 'Health/resources/carc_reference_map.json'
    if p.exists():
        try:
            obj = json.loads(p.read_text(encoding='utf-8'))
            for row in (obj.get('mappings') or []):
                if isinstance(row, dict) and row.get('carc') and isinstance(row.get('refs'), list):
                    hints[str(row['carc']).upper()] = [str(x) for x in row['refs']]
        except Exception:
            pass
    return hints

CARC_REF_HINTS = _load_carc_ref_hints()
FACTUAL_RE = re.compile(
    r'(\$[0-9][0-9,]*(?:\.[0-9]{2})?|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\bCO-\d+\b|\bdenied\b|\bbilled\b|\bcharged\b|\bpaid\b|\bapproved\b|\boverpaid\b|\bunderpaid\b|\bclaim\b)',
    re.IGNORECASE,
)
BOILERPLATE_PREFIXES = (
    'dear ', 'hello', 'thank you', 'sincerely', 'regards', 're:', 'subject:', 'to:', 'from:',
    'date:', 'phone:', 'email:', 'address:', 'city,', 'documents included', 'what i am asking for',
    '#', '>', '---',
)


def load_reference_ids(path: Path | None, *, required: bool = False) -> set[str]:
    ids: set[str] = set()
    if path is None:
        if required:
            raise FileNotFoundError("references file is required but was not provided")
        return ids
    if not path.exists():
        if required:
            raise FileNotFoundError(f"references file not found: {path}")
        return ids
    with path.open('r', encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            ref_id = (row.get('ref_id') or '').strip()
            if ref_id:
                ids.add(ref_id.upper())
    if required and not ids:
        raise ValueError(f"references file has no ref_id entries: {path}")
    return ids


def _is_boilerplate(line: str) -> bool:
    low = line.strip().lower()
    if not low:
        return True
    return low.startswith(BOILERPLATE_PREFIXES)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    ap.add_argument('--references', help='Optional REFERENCES.csv to validate [REF:*] ids against')
    ap.add_argument('--require-citations', action='store_true', help='Fail when factual assertion lines lack evidence citations')
    args = ap.parse_args(argv)

    text = Path(args.file).read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    ref_path = Path(args.references) if args.references else None
    if args.require_citations and ref_path is None:
        print(json.dumps({'ok': False, 'file': args.file, 'findings': [{'code': 'REFERENCES_REQUIRED', 'error': '--require-citations requires --references <REFERENCES.csv>'}], 'has_citation': False}, ensure_ascii=False, indent=2))
        return 1
    try:
        ref_ids = load_reference_ids(ref_path, required=bool(args.references) or bool(args.require_citations))
    except Exception as e:
        print(json.dumps({'ok': False, 'file': args.file, 'findings': [{'code': 'REFERENCES_LOAD_ERROR', 'error': str(e)}], 'has_citation': False}, ensure_ascii=False, indent=2))
        return 1
    findings = []

    for pat in PLACEHOLDERS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings.append({'code': 'PLACEHOLDER_LEFT', 'match': m.group(0)[:80]})
    for pat in PROMISES:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings.append({'code': 'PROMISE_LANGUAGE', 'match': m.group(0)[:80]})

    for m in re.finditer(r'effective\s+(20\d{2}-\d{2}-\d{2})', text, re.IGNORECASE):
        findings.append({'code': 'EFFECTIVE_DATE_PRESENT_REVIEW', 'date': m.group(1)})

    # Evidence citation checks.
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        if _is_boilerplate(stripped):
            continue
        # strip markdown list markers
        body = re.sub(r'^[\-\*\d\.\)\s]+', '', stripped).strip()
        if not body or _is_boilerplate(body):
            continue
        if FACTUAL_RE.search(body) and not CITATION_RE.search(body):
            findings.append({
                'code': 'FACTUAL_LINE_MISSING_CITATION',
                'line': i,
                'text': body[:120],
                'hint': 'Add [REF:...] / [EVID:...] / (see: ...) linking to evidence or REFERENCES.csv',
            })
        for carc, refs in CARC_REF_HINTS.items():
            if re.search(r'\b' + re.escape(carc) + r'\b', body, re.IGNORECASE) and not CITATION_RE.search(body):
                findings.append({'code':'CARC_REFERENCE_SUGGESTION','line':i,'carc':carc,'suggested_refs':refs})
        for cm in re.finditer(r'\[REF:([A-Z0-9._-]+)\]', stripped, re.IGNORECASE):
            ref = cm.group(1).upper()
            if ref_ids and f"REF-{ref}" not in ref_ids and ref not in ref_ids and f"REF:{ref}" not in ref_ids:
                # accept either [REF:REF-EOB] or [REF:EOB] style against ref_ids
                normalized = ref if ref.startswith('REF-') else f'REF-{ref}'
                if normalized not in ref_ids and ref not in ref_ids:
                    findings.append({'code': 'UNKNOWN_REFERENCE_ID', 'line': i, 'ref': cm.group(0)})

    has_citation = bool(CITATION_RE.search(text))
    if args.require_citations and not has_citation:
        findings.append({'code': 'NO_EVIDENCE_CITATIONS', 'hint': 'Add at least one [REF:...] citation tied to REFERENCES.csv / evidence.'})

    blocking_codes = {'PLACEHOLDER_LEFT', 'PROMISE_LANGUAGE'}
    if args.require_citations:
        blocking_codes |= {'FACTUAL_LINE_MISSING_CITATION', 'UNKNOWN_REFERENCE_ID', 'NO_EVIDENCE_CITATIONS'}
    ok = not any(f['code'] in blocking_codes for f in findings)
    print(json.dumps({'ok': ok, 'file': args.file, 'findings': findings, 'has_citation': has_citation}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
