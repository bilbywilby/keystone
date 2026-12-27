#!/usr/bin/env python3
"""Static smoke checks for the hosted UI bundle (no browser required)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=", re.IGNORECASE)
INLINE_STYLE_ATTR_RE = re.compile(r"""\sstyle\s*=\s*["']""", re.IGNORECASE)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>", re.IGNORECASE)
INLINE_SCRIPT_RE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>", re.IGNORECASE)
CSP_META_RE = re.compile(r'http-equiv=["\']?Content-Security-Policy["\']?', re.IGNORECASE)


class _RefChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "script" and "src" in attr_map:
            self.refs.append(("script", attr_map["src"]))
        if tag.lower() == "link" and attr_map.get("rel", "").lower() == "stylesheet" and "href" in attr_map:
            self.refs.append(("stylesheet", attr_map["href"]))


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist/hosted"))
    args = parser.parse_args()
    dist = args.dist
    errors: list[str] = []

    required = [
        dist / "index.html",
        dist / "triage.html",
        dist / "404.html",
        dist / "favicon.svg",
        dist / "robots.txt",
        dist / "csp-manifest.json",
        dist / "headers.caddy",
    ]
    for p in required:
        if not p.is_file():
            errors.append(f"missing required file: {p}")

    if errors:
        for e in errors:
            fail(e)
        return 1

    manifest = json.loads((dist / "csp-manifest.json").read_text(encoding="utf-8"))
    csp = manifest.get("csp", "")
    for token in ["script-src 'self'", "style-src 'self'", "frame-ancestors 'none'"]:
        if token not in csp:
            errors.append(f"CSP missing token: {token}")
    if "'unsafe-inline'" in csp:
        errors.append("CSP must not contain 'unsafe-inline'")

    for page in ["index.html", "triage.html", "404.html"]:
        html = (dist / page).read_text(encoding="utf-8")
        if STYLE_BLOCK_RE.search(html):
            errors.append(f"{page}: contains <style> block")
        if INLINE_SCRIPT_RE.search(html):
            errors.append(f"{page}: contains inline <script> block")
        if EVENT_ATTR_RE.search(html):
            errors.append(f"{page}: contains inline event handler attribute")
        if INLINE_STYLE_ATTR_RE.search(html):
            errors.append(f"{page}: contains inline style attribute")
        if CSP_META_RE.search(html):
            errors.append(f"{page}: hosted output should not carry CSP meta (use HTTP header)")

        checker = _RefChecker()
        checker.feed(html)
        for kind, ref in checker.refs:
            if "://" in ref or ref.startswith("data:"):
                continue
            target = (dist / ref).resolve()
            # keep resolution inside dist
            try:
                target.relative_to(dist.resolve())
            except Exception:
                errors.append(f"{page}: ref escapes dist: {ref}")
                continue
            if not target.is_file():
                errors.append(f"{page}: missing {kind} ref target: {ref}")

        meta = manifest.get("pages", {}).get(page)
        if not meta:
            errors.append(f"manifest missing page entry: {page}")
        else:
            for k in ("css", "js"):
                rel = meta.get(k)
                if rel and not (dist / rel).is_file():
                    errors.append(f"{page}: manifest {k} missing: {rel}")

    # sankey dependency should be present for index
    if not (dist / "sankey_delta.js").is_file():
        errors.append("missing sankey_delta.js in hosted dist")

    if errors:
        for e in errors:
            fail(e)
        print(f"{len(errors)} smoke check(s) failed.", file=sys.stderr)
        return 1

    print(f"OK: hosted UI smoke checks passed ({dist})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
