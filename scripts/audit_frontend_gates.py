#!/usr/bin/env python3
"""Static release-gate auditor for Keystone Health app HTML (stdlib-only)."""

from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


class DocumentInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.has_utf8 = False
        self.viewport_blocks_zoom = False
        self.has_main = False
        self.has_skip_link = False
        self.has_csp = False
        self.has_noscript = False
        self.missing_alt_imgs: list[str] = []
        self.unpinned_external_scripts: list[str] = []
        self.unsafe_blank_links: list[str] = []
        self.external_urls: list[str] = []
        self._in_noscript = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()

        if t == "html":
            lang = attr_map.get("lang", "").strip()
            if lang:
                self.html_lang = lang
        elif t == "meta":
            if attr_map.get("charset", "").strip().lower() == "utf-8":
                self.has_utf8 = True
            name = attr_map.get("name", "").strip().lower()
            http_equiv = attr_map.get("http-equiv", "").strip().lower()
            content = attr_map.get("content", "").lower()
            if name == "viewport" and ("user-scalable=no" in content or "maximum-scale=1" in content):
                self.viewport_blocks_zoom = True
            if http_equiv == "content-security-policy" and "default-src" in content:
                self.has_csp = True
        elif t == "main":
            self.has_main = True
        elif t == "noscript":
            self._in_noscript = True
            self.has_noscript = True
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href.startswith("#") and len(href) > 1:
                self.has_skip_link = True
            if attr_map.get("target", "").strip().lower() == "_blank":
                rel_tokens = set(attr_map.get("rel", "").lower().split())
                if not {"noopener", "noreferrer"}.issubset(rel_tokens):
                    self.unsafe_blank_links.append(href or "<anchor>")
            if href.startswith(("http://", "https://", "//")):
                self.external_urls.append(href)
        elif t == "img":
            if "alt" not in attr_map:
                self.missing_alt_imgs.append(attr_map.get("src", "<img-no-src>"))
        elif t == "script":
            src = attr_map.get("src", "").strip()
            if src.startswith(("http://", "https://", "//")):
                self.external_urls.append(src)
                if not attr_map.get("integrity", "").strip():
                    self.unpinned_external_scripts.append(src)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "noscript":
            self._in_noscript = False


def audit_target(html_path: Path, config: dict[str, Any], asset_root: Path, csp_header: str = "") -> list[str]:
    failures: list[str] = []
    if html_path.is_symlink() or not html_path.is_file():
        return [f"IO-001: Invalid or symlink HTML target: {html_path}"]

    inspector = DocumentInspector()
    inspector.feed(html_path.read_text(encoding="utf-8"))
    name = html_path.name

    if not inspector.html_lang:
        failures.append(f"{name}: HTML-001 [Critical] <html> missing non-empty lang attribute")
    if not inspector.has_utf8:
        failures.append(f"{name}: HTML-002 [Critical] <meta charset='utf-8'> missing")
    if inspector.viewport_blocks_zoom:
        failures.append(f"{name}: A11Y-001 [Critical] viewport disables user zoom")
    if not inspector.has_main:
        failures.append(f"{name}: A11Y-002 [Critical] <main> landmark missing")
    if not inspector.has_skip_link:
        failures.append(f"{name}: A11Y-003 [Critical] skip-to-content anchor missing")
    if inspector.missing_alt_imgs:
        failures.append(f"{name}: A11Y-004 [High] <img> missing alt attribute: {inspector.missing_alt_imgs}")
    csp_ok = inspector.has_csp or bool(csp_header.strip())
    if config.get("require_csp_meta_or_header", True) and not csp_ok:
        failures.append(f"{name}: SEC-001 [Critical] Content-Security-Policy meta/header missing")
    if inspector.unpinned_external_scripts:
        failures.append(f"{name}: SEC-002 [Critical] external <script> without SRI integrity: {inspector.unpinned_external_scripts}")
    if inspector.unsafe_blank_links:
        failures.append(f"{name}: SEC-003 [High] target='_blank' missing rel='noopener noreferrer': {inspector.unsafe_blank_links}")

    forbidden_hosts = tuple(h.lower() for h in config.get("forbidden_external_hosts", []))
    for url in inspector.external_urls:
        low = url.lower()
        if any(host in low for host in forbidden_hosts):
            failures.append(f"{name}: PRIV-001 [Critical] forbidden tracker/CDN URL detected: {url}")

    js_bytes = sum(p.stat().st_size for p in asset_root.rglob("*.js") if p.is_file() and not p.is_symlink())
    css_bytes = sum(p.stat().st_size for p in asset_root.rglob("*.css") if p.is_file() and not p.is_symlink())
    if js_bytes > int(config.get("max_js_bundle_bytes", 256000)):
        failures.append(f"{name}: PERF-001 [High] JS payload {js_bytes}B exceeds budget")
    if css_bytes > int(config.get("max_css_bundle_bytes", 65536)):
        failures.append(f"{name}: PERF-001 [High] CSS payload {css_bytes}B exceeds budget")

    return failures


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", action="append", required=True, help="HTML file to audit (repeatable)")
    ap.add_argument("--config", required=True)
    ap.add_argument("--asset-root", required=True)
    ap.add_argument("--csp-header", default="", help="Treat CSP as present when delivered via HTTP header (hosted builds)")
    args = ap.parse_args(argv[1:])

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    asset_root = Path(args.asset_root)
    failures: list[str] = []
    for html in args.html:
        failures.extend(audit_target(Path(html), config, asset_root, csp_header=args.csp_header))

    if failures:
        for item in failures:
            print(f"FAIL: {item}", file=sys.stderr)
        print(json.dumps({"ok": False, "failures": failures}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "files": args.html}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
