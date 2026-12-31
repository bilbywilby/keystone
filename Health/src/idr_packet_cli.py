#!/usr/bin/env python3
"""Deterministic JSON/Markdown/HTML export CLI for appeal & IDR packets."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

from src.appeal_packet_io import atomic_write_bytes
from src.appeal_idr_packet import Exhibit, Finding, render_appeal_idr_packet

MANIFEST_NAME = "MANIFEST.sha256"
CHUNK_SIZE = 65536


class PacketCLIError(RuntimeError):
    """Raised when packet export or manifest verification fails."""


def _read_regular_bytes(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise PacketCLIError(f"Cannot safely open {path}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PacketCLIError(f"Not a regular file: {path}")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, CHUNK_SIZE)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(_read_regular_bytes(path)).hexdigest()


def _reject_symlink_parents(path: Path) -> None:
    absolute = path if path.is_absolute() else (Path.cwd() / path)
    current = Path(absolute.anchor)
    for part in absolute.parts[1:] if absolute.anchor else absolute.parts:
        current = current / part
        if current.is_symlink():
            raise PacketCLIError(f"Refusing symlink path component: {current}")


def _ensure_private_dir(path: Path) -> Path:
    _reject_symlink_parents(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)
    return path


def _load_packet(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(_read_regular_bytes(path).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PacketCLIError(f"Invalid packet JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise PacketCLIError("Packet root must be a JSON object")
    if "exhibits" not in payload or not isinstance(payload["exhibits"], list):
        raise PacketCLIError("Packet must contain an 'exhibits' list")
    return payload


def _resolve_exhibits(
    exhibits: Sequence[Mapping[str, Any]],
    exhibits_dir: Path | None,
    strict: bool,
) -> list[dict[str, Any]]:
    resolved: list[dict[str, Any]] = []
    for index, item in enumerate(exhibits):
        if not isinstance(item, Mapping):
            raise PacketCLIError(f"Exhibit at index {index} must be an object")
        exhibit_id = str(item.get("id") or item.get("exhibit_id") or f"EX-{index + 1:02d}")
        rel_path = str(item.get("path") or item.get("filename") or "").strip()
        expected_sha = str(item.get("sha256") or item.get("sha256_digest") or "").strip().lower()
        rationale = item.get("rationale")

        entry = dict(item)
        entry["id"] = exhibit_id
        entry["status"] = "declared"
        if strict and not rationale:
            raise PacketCLIError(f"Missing rationale for exhibit {exhibit_id} in strict mode")

        if exhibits_dir is not None and rel_path:
            root = exhibits_dir.resolve(strict=True)
            if ".." in Path(rel_path).parts or Path(rel_path).is_absolute():
                raise PacketCLIError(f"Unsafe exhibit path blocked: {exhibit_id}: {rel_path}")
            candidate = root / rel_path
            try:
                candidate.resolve(strict=False).relative_to(root)
            except (OSError, ValueError) as exc:
                raise PacketCLIError(f"Path traversal blocked for exhibit {exhibit_id}: {rel_path}") from exc
            _reject_symlink_parents(candidate)
            if not candidate.exists():
                if strict:
                    raise PacketCLIError(f"Missing exhibit file for {exhibit_id}: {rel_path}")
                entry["status"] = "missing"
            else:
                actual_sha = _sha256_file(candidate)
                entry["resolved_sha256"] = actual_sha
                if expected_sha and actual_sha != expected_sha:
                    raise PacketCLIError(
                        f"SHA-256 mismatch for exhibit {exhibit_id}: expected {expected_sha}, got {actual_sha}"
                    )
                entry["status"] = "verified" if expected_sha else "hashed"
        resolved.append(entry)
    return resolved


def _render_jsonl(packet: Mapping[str, Any], exhibits: Sequence[Mapping[str, Any]]) -> bytes:
    lines = [json.dumps({
        "record_type": "packet_meta",
        "packet_id": packet.get("packet_id", "unknown"),
        "schema_version": packet.get("schema_version", "1.0"),
        "exhibit_count": len(exhibits),
    }, sort_keys=True, separators=(",", ":"))]
    for exhibit in exhibits:
        lines.append(json.dumps({"record_type": "exhibit", **exhibit}, sort_keys=True, separators=(",", ":")))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _render_html(packet: Mapping[str, Any], exhibits: Sequence[Mapping[str, Any]]) -> bytes:
    packet_id = html.escape(str(packet.get("packet_id", "unknown")))
    rows = []
    for exhibit in exhibits:
        exhibit_id = html.escape(str(exhibit.get("id", "")))
        status = html.escape(str(exhibit.get("status", "")))
        digest = html.escape(str(exhibit.get("resolved_sha256") or exhibit.get("sha256") or exhibit.get("sha256_digest") or ""))
        rationale = html.escape(str(exhibit.get("rationale") or ""))
        rows.append(f"<tr><td>{exhibit_id}</td><td>{status}</td><td><code>{digest}</code></td><td>{rationale}</td></tr>")
    document = (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>IDR Evidence Packet {packet_id}</title>"
        "<style>body{font-family:sans-serif;margin:1.5rem}table{border-collapse:collapse;width:100%}"
        "th,td{border:1px solid #444;padding:.4rem;text-align:left}</style></head><body>"
        f"<h1>IDR Evidence Packet: {packet_id}</h1><table><thead><tr><th>Exhibit</th><th>Status</th><th>SHA-256</th><th>Rationale</th></tr></thead><tbody>"
        f"{''.join(rows)}</tbody></table></body></html>\n"
    )
    return document.encode("utf-8")


def _render_markdown(packet: Mapping[str, Any], exhibits: Sequence[Mapping[str, Any]]) -> bytes:
    metadata = dict(packet.get("metadata") or {})
    metadata.setdefault("packet_id", packet.get("packet_id", "unknown"))
    claim_summary = dict(packet.get("claim_summary") or {})
    findings = []
    for index, item in enumerate(packet.get("findings") or []):
        if not isinstance(item, Mapping):
            raise PacketCLIError(f"Finding at index {index} must be an object")
        findings.append(Finding(
            finding_id=str(item.get("finding_id") or f"F-{index + 1:02d}"),
            severity=str(item.get("severity") or "MEDIUM"),
            rule_code=str(item.get("rule_code") or "UNKNOWN"),
            title=str(item.get("title") or "Audit Finding"),
            summary=str(item.get("summary") or ""),
            statute_citation=str(item.get("statute_citation") or "N/A"),
            denial_integrity_status=str(item.get("denial_integrity_status") or "PASS"),
            payer_denial_text_redacted=str(item.get("payer_denial_text_redacted") or "N/A"),
            observed_value=str(item.get("observed_value") or "N/A"),
            threshold_value=str(item.get("threshold_value") or "N/A"),
            variance_value=str(item.get("variance_value") or "N/A"),
            rebuttal_narrative=str(item.get("rebuttal_narrative") or ""),
            benchmark_or_method=str(item.get("benchmark_or_method") or "N/A"),
            consensus=dict(item.get("consensus") or {}),
            line_items=tuple(item.get("line_items") or ()),
            exhibit_ids=tuple(item.get("exhibit_ids") or ()),
            required_action=str(item.get("required_action") or "Review and attach supporting documentation"),
        ))
    packet_exhibits = []
    exhibit_lookup = {str(ex.get("id")): ex for ex in exhibits}
    for index, item in enumerate(exhibits):
        expected_sha = str(item.get("resolved_sha256") or item.get("sha256") or item.get("sha256_digest") or "")
        packet_exhibits.append(Exhibit(
            exhibit_id=str(item.get("id") or f"EX-{index + 1:02d}"),
            filename=str(item.get("path") or item.get("filename") or ""),
            role=str(item.get("role") or "Evidence"),
            mime_type=str(item.get("mime_type") or "application/octet-stream"),
            redaction_status=str(item.get("redaction_status") or "HMAC-SHA256 scrubbed"),
            sha256_digest=expected_sha or None,
        ))
    if not findings:
        raise PacketCLIError("Packet must contain at least one HIGH or MEDIUM finding")
    rendered = render_appeal_idr_packet(
        metadata,
        claim_summary,
        findings,
        packet_exhibits,
        chronology=tuple(packet.get("chronology") or ()),
        allow_missing_rationale_override=False,
    )
    return rendered.encode("utf-8")


def write_manifest(out_dir: Path, manifest_name: str = MANIFEST_NAME) -> Path:
    entries: list[tuple[bytes, str, str]] = []
    for item in sorted(out_dir.iterdir(), key=lambda p: p.name.encode("utf-8")):
        if item.name == manifest_name or item.name.endswith(".tmp"):
            continue
        if item.is_symlink():
            raise PacketCLIError(f"Refusing symlink in export directory: {item}")
        if item.is_file():
            entries.append((item.name.encode("utf-8"), _sha256_file(item), item.name))
    entries.sort(key=lambda entry: entry[0])
    payload = "".join(f"{digest}  {name}\n" for _, digest, name in entries).encode("utf-8")
    manifest_path = out_dir / manifest_name
    atomic_write_bytes(manifest_path, payload, mode=0o600)
    return manifest_path


def verify_manifest(out_dir: Path, manifest_name: str = MANIFEST_NAME) -> tuple[bool, list[str]]:
    _reject_symlink_parents(out_dir)
    manifest_path = out_dir / manifest_name
    if not manifest_path.exists() or manifest_path.is_symlink():
        return False, [f"Missing or unsafe manifest: {manifest_path}"]
    try:
        lines = _read_regular_bytes(manifest_path).decode("utf-8").splitlines()
    except (PacketCLIError, UnicodeDecodeError) as exc:
        return False, [str(exc)]

    listed_names: list[str] = []
    listed_bytes: list[bytes] = []
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    for line_number, line in enumerate(lines, start=1):
        if not line:
            errors.append(f"Blank manifest line {line_number}")
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            errors.append(f"Malformed manifest line {line_number}: {line}")
            continue
        expected_sha, rel_name = parts
        if len(expected_sha) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_sha):
            errors.append(f"Invalid SHA-256 digest on manifest line {line_number}")
        rel_path = Path(rel_name)
        if rel_path.is_absolute() or ".." in rel_path.parts or rel_name in {"", ".", "./"}:
            errors.append(f"Unsafe manifest path on line {line_number}: {rel_name}")
            continue
        if rel_name in listed_names:
            errors.append(f"Duplicate manifest path: {rel_name}")
            continue
        listed_names.append(rel_name)
        listed_bytes.append(rel_name.encode("utf-8"))
        entries.append((expected_sha, rel_name))

    if listed_bytes != sorted(listed_bytes):
        errors.append("MANIFEST.sha256 is not sorted by UTF-8 byte order")

    for expected_sha, rel_name in entries:
        target = out_dir / rel_name
        if target.is_symlink():
            errors.append(f"Refusing symlink artifact: {rel_name}")
            continue
        if not target.is_file():
            errors.append(f"Missing artifact listed in manifest: {rel_name}")
            continue
        actual_sha = _sha256_file(target)
        if actual_sha != expected_sha.lower():
            errors.append(f"Digest mismatch for {rel_name}: expected {expected_sha}, got {actual_sha}")

    actual_names = sorted(
        item.name.encode("utf-8")
        for item in out_dir.iterdir()
        if item.name != manifest_name and not item.is_symlink() and item.is_file()
    )
    for rel_name_bytes in actual_names:
        rel_name = rel_name_bytes.decode("utf-8")
        if rel_name not in listed_names:
            errors.append(f"Artifact not listed in manifest: {rel_name}")
    return not errors, errors


def cmd_export_bundle(args: argparse.Namespace) -> int:
    packet_path = Path(args.packet)
    packet = _load_packet(packet_path)
    exhibits_dir = Path(args.exhibits_dir) if args.exhibits_dir else None
    exhibits = _resolve_exhibits(packet["exhibits"], exhibits_dir, args.strict)
    out_dir = Path(args.out_dir)
    _reject_symlink_parents(out_dir)
    parent = out_dir.parent
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(parent, 0o700)

    staging = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.staging.", dir=str(parent)))
    os.chmod(staging, 0o700)
    try:
        formats = set(args.format or ["jsonl", "html"])
        if "jsonl" in formats:
            atomic_write_bytes(staging / "packet.jsonl", _render_jsonl(packet, exhibits), mode=0o600)
        if "html" in formats:
            atomic_write_bytes(staging / "packet.html", _render_html(packet, exhibits), mode=0o600)
        if "json" in formats:
            payload = json.dumps({**packet, "exhibits": exhibits}, indent=2, sort_keys=True) + "\n"
            atomic_write_bytes(staging / "packet.resolved.json", payload.encode("utf-8"), mode=0o600)
        if "md" in formats or "markdown" in formats:
            atomic_write_bytes(staging / "packet.md", _render_markdown(packet, exhibits), mode=0o600)

        manifest_path = write_manifest(staging)
        if args.verify:
            ok, errors = verify_manifest(staging)
            if not ok:
                raise PacketCLIError("Post-export manifest verification failed:\n" + "\n".join(errors))

        if out_dir.exists():
            if out_dir.is_symlink() or not out_dir.is_dir():
                raise PacketCLIError(f"Refusing unsafe output destination: {out_dir}")
            backup = parent / f".{out_dir.name}.previous.{os.getpid()}"
            if backup.exists():
                raise PacketCLIError(f"Backup path already exists: {backup}")
            os.replace(out_dir, backup)
            try:
                os.replace(staging, out_dir)
            except Exception:
                os.replace(backup, out_dir)
                raise
            import shutil
            shutil.rmtree(backup)
        else:
            os.replace(staging, out_dir)
    except Exception:
        if staging.exists():
            for root, dirs, files in os.walk(staging, topdown=False):
                for name in files:
                    Path(root, name).unlink(missing_ok=True)
                for name in dirs:
                    Path(root, name).rmdir()
            staging.rmdir()
        raise

    print(f"Exported bundle to {out_dir} (manifest: {manifest_path.name})")
    return 0


def cmd_verify_manifest(args: argparse.Namespace) -> int:
    ok, errors = verify_manifest(Path(args.dir), args.manifest_name)
    if not ok:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"OK: {Path(args.dir) / args.manifest_name} verified")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="idr-packet", description="Keystone Health appeal / IDR packet export")
    subcommands = parser.add_subparsers(dest="command", required=True)

    export = subcommands.add_parser("export-bundle", help="Export a deterministic packet bundle")
    export.add_argument("--packet", required=True)
    export.add_argument("--exhibits-dir")
    export.add_argument("--out-dir", required=True)
    export.add_argument("--format", action="append", choices=["jsonl", "html", "json", "md", "markdown"])
    export.add_argument("--strict", action="store_true")
    export.add_argument("--verify", action="store_true", default=True)
    export.set_defaults(func=cmd_export_bundle)

    verify = subcommands.add_parser("verify-manifest", help="Verify bundle files")
    verify.add_argument("--dir", required=True)
    verify.add_argument("--manifest-name", default=MANIFEST_NAME)
    verify.set_defaults(func=cmd_verify_manifest)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (PacketCLIError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
