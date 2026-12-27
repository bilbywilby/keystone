#!/usr/bin/env python3
"""Externalize inline CSS/JS into a hosted build while preserving file:// HTML."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=", re.IGNORECASE)
INLINE_STYLE_ATTR_RE = re.compile(r"""\sstyle\s*=\s*["']""", re.IGNORECASE)
STYLE_BLOCK_RE = re.compile(
    r"<style\b[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL
)
INLINE_SCRIPT_RE = re.compile(
    r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL
)
CSP_META_RE = re.compile(
    r'<meta\b[^>]*http-equiv=["\']?Content-Security-Policy["\']?[^>]*>\s*',
    re.IGNORECASE,
)


class _ScriptSrcChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.srcs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "script":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if "src" in attr_map:
                self.srcs.append(attr_map["src"])


def _sha256_prefix(data: bytes, length: int = 12) -> str:
    return hashlib.sha256(data).hexdigest()[:length]


def _atomic_write_bytes(target: Path, data: bytes, mode: int = 0o644) -> None:
    if target.is_symlink():
        raise RuntimeError(f"Refusing to overwrite symlink: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _assert_no_symlinks(path: Path) -> None:
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink path: {path}")


def _extract_page(html_text: str, page_stem: str, assets_dir: Path) -> tuple[str, dict]:
    if EVENT_ATTR_RE.search(html_text):
        raise ValueError(f"{page_stem}.html contains inline event handler attributes (on*)")
    if INLINE_STYLE_ATTR_RE.search(html_text):
        raise ValueError(f"{page_stem}.html contains inline style attributes; move styles to CSS for strict CSP")

    css_parts: list[str] = []
    for match in STYLE_BLOCK_RE.finditer(html_text):
        body = match.group(1).strip()
        if body:
            css_parts.append(body)

    js_parts: list[str] = []
    for match in INLINE_SCRIPT_RE.finditer(html_text):
        body = match.group(1).strip()
        if body:
            js_parts.append(body)

    css_bytes = ("\n\n".join(css_parts) + "\n").encode("utf-8") if css_parts else b""
    js_bytes = ("\n\n".join(js_parts) + "\n").encode("utf-8") if js_parts else b""

    css_hash = _sha256_prefix(css_bytes) if css_bytes else ""
    js_hash = _sha256_prefix(js_bytes) if js_bytes else ""

    css_rel = f"assets/{page_stem}.{css_hash}.css" if css_bytes else ""
    js_rel = f"assets/{page_stem}.{js_hash}.js" if js_bytes else ""

    if css_bytes:
        _atomic_write_bytes(assets_dir / f"{page_stem}.{css_hash}.css", css_bytes)
    if js_bytes:
        _atomic_write_bytes(assets_dir / f"{page_stem}.{js_hash}.js", js_bytes)

    # Remove <meta http-equiv="Content-Security-Policy"> so HTTP headers govern hosted CSP.
    hosted_html = CSP_META_RE.sub("", html_text)
    hosted_html = STYLE_BLOCK_RE.sub("", hosted_html)
    hosted_html = INLINE_SCRIPT_RE.sub("", hosted_html)

    if css_rel:
        link_tag = f'<link rel="stylesheet" href="{css_rel}">'
        if "</head>" in hosted_html:
            hosted_html = hosted_html.replace("</head>", f"  {link_tag}\n</head>", 1)
        else:
            hosted_html = link_tag + "\n" + hosted_html

    script_tags: list[str] = []
    if js_rel:
        script_tags.append(f'<script src="{js_rel}" defer></script>')

    if script_tags:
        joined_scripts = "\n  ".join(script_tags)
        if "</body>" in hosted_html:
            hosted_html = hosted_html.replace("</body>", f"  {joined_scripts}\n</body>", 1)
        else:
            hosted_html = hosted_html + "\n" + joined_scripts

    # Guard against leftover inline blocks.
    if STYLE_BLOCK_RE.search(hosted_html) or INLINE_SCRIPT_RE.search(hosted_html):
        raise RuntimeError(f"Residual inline style/script remained in hosted {page_stem}.html")

    checker = _ScriptSrcChecker()
    checker.feed(hosted_html)

    meta = {
        "css": css_rel,
        "css_sha256": hashlib.sha256(css_bytes).hexdigest() if css_bytes else None,
        "js": js_rel,
        "js_sha256": hashlib.sha256(js_bytes).hexdigest() if js_bytes else None,
        "script_srcs": checker.srcs,
    }
    return hosted_html, meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir", type=Path, default=Path("app"))
    parser.add_argument("--out-dir", type=Path, default=Path("dist/hosted"))
    parser.add_argument(
        "--pages",
        nargs="+",
        default=["index.html", "triage.html", "404.html"],
        help="HTML entrypoints inside --app-dir",
    )
    args = parser.parse_args()

    app_dir = args.app_dir
    out_dir = args.out_dir
    assets_dir = out_dir / "assets"

    _assert_no_symlinks(app_dir)
    _assert_no_symlinks(out_dir)

    manifest: dict[str, dict] = {}
    for page in args.pages:
        src_path = app_dir / page
        _assert_no_symlinks(src_path)
        if not src_path.is_file():
            print(f"Missing source HTML: {src_path}", file=sys.stderr)
            return 1

        stem = Path(page).stem
        html_text = src_path.read_text(encoding="utf-8")
        hosted_html, meta = _extract_page(html_text, stem, assets_dir)

        # Copy sibling local JS dependencies (e.g., sankey_delta.js) if referenced.
        for src_ref in meta["script_srcs"]:
            if "://" in src_ref or src_ref.startswith("/") or src_ref.startswith("assets/"):
                continue
            dep_src = app_dir / src_ref
            dep_dst = out_dir / src_ref
            _assert_no_symlinks(dep_src)
            if dep_src.is_file():
                _atomic_write_bytes(dep_dst, dep_src.read_bytes())

        _atomic_write_bytes(out_dir / page, hosted_html.encode("utf-8"))
        manifest[page] = meta

    csp_header = (
        "default-src 'none'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data: blob:; "
        "connect-src 'none'; "
        "base-uri 'none'; "
        "form-action 'none'; "
        "frame-ancestors 'none'"
    )

    _atomic_write_bytes(
        out_dir / "csp-manifest.json",
        (json.dumps({"csp": csp_header, "pages": manifest}, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    )
    _atomic_write_bytes(
        out_dir / "headers.caddy",
        f'header Content-Security-Policy "{csp_header}"\n'.encode("utf-8"),
    )

    # Copy static assets that are safe to serve as-is.
    for name in ["favicon.svg", "robots.txt"]:
        src = app_dir / name
        if src.is_file():
            _assert_no_symlinks(src)
            _atomic_write_bytes(out_dir / name, src.read_bytes())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
