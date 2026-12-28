#!/usr/bin/env python3
"""Fail-closed reviewer packet bundler (stdlib-only).

Pre-flight gates before writing to --out-dir:
- refuse symlinks / unsafe names / overwrite / out-of-tree escapes
- JSON (*.json): scan via Health/src/intake_redact.redact_payload; fail closed on blocked PII
  unless --write-redacted-json is set (then write redacted copy + REDACTION_AUDIT.json)
- letter/text (*.md, *.txt): require --references and pass scripts/letter_linter.py
  --file <letter> --require-citations --references <REFERENCES.csv>
Writes deterministic sorted MANIFEST.sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
LETTER_SUFFIXES = {".md"}  # .md letters require citation lint when references provided/required
TEXT_SUFFIXES = {".md", ".txt"}
JSON_SUFFIXES = {".json"}


class PacketGateError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_bytes(dest: Path, data: bytes, mode: int = 0o600) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", dir=str(dest.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp, dest)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, text: str, mode: int = 0o600) -> None:
    atomic_write_bytes(path, text.encode("utf-8"), mode=mode)


def assert_safe_regular_file(path: Path, label: str) -> None:
    if path.is_symlink():
        raise PacketGateError(f"SYMLINK_REFUSED:{label}:{path}")
    for parent in [path, *path.parents]:
        if parent.exists() and parent.is_symlink():
            raise PacketGateError(f"SYMLINK_PARENT_REFUSED:{label}:{parent}")
    try:
        st = os.lstat(path)
    except FileNotFoundError as e:
        raise PacketGateError(f"MISSING_FILE:{label}:{path}") from e
    if not stat.S_ISREG(st.st_mode):
        raise PacketGateError(f"NOT_REGULAR_FILE:{label}:{path}")
    if not SAFE_NAME_RE.match(path.name) or path.name in {".", ".."}:
        raise PacketGateError(f"UNSAFE_FILENAME:{label}:{path.name}")


def load_redact_fn(repo_root: Path):
    redact_path = repo_root / "Health" / "src" / "intake_redact.py"
    assert_safe_regular_file(redact_path, "intake_redact")
    spec = importlib.util.spec_from_file_location("intake_redact", str(redact_path))
    if spec is None or spec.loader is None:
        raise PacketGateError("REDACT_MODULE_LOAD_ERROR")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "redact_payload", None)
    if not callable(fn):
        raise PacketGateError("REDACT_ENTRYPOINT_MISSING:redact_payload")
    return fn


def run_letter_linter(linter_path: Path, letter_path: Path, references_path: Path) -> None:
    assert_safe_regular_file(linter_path, "letter_linter")
    assert_safe_regular_file(references_path, "references")
    cmd = [
        sys.executable, str(linter_path),
        "--file", str(letter_path),
        "--require-citations",
        "--references", str(references_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().replace("\n", " | ")
        raise PacketGateError(f"LETTER_LINT_FAILED:{letter_path.name}:rc={proc.returncode}:{detail}")


def check_json_payload(src: Path, redact_fn, write_redacted_json: bool) -> tuple[bytes, list[str]]:
    raw = src.read_text(encoding="utf-8")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        raise PacketGateError(f"INVALID_JSON:{src.name}:{e}") from e
    redacted, blocked = redact_fn(payload)
    if not isinstance(blocked, list):
        raise PacketGateError(f"REDACT_INVALID_RETURN:{src.name}")
    if blocked and not write_redacted_json:
        raise PacketGateError(f"PII_DETECTED_FAIL_CLOSED:{src.name}:{','.join(sorted(map(str, blocked)))}")
    out = json.dumps(redacted, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return out.encode("utf-8"), sorted(map(str, blocked))


def generate_deadline_ics_bytes(deadline_json: Path, repo_root: Path) -> bytes:
    assert_safe_regular_file(deadline_json, "deadline_json")
    radar = repo_root / "scripts" / "deadline_radar_ics.py"
    assert_safe_regular_file(radar, "deadline_radar_ics")
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "deadlines.ics"
        cmd = [sys.executable, str(radar), "--input", str(deadline_json), "--out", str(out)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip().replace("\n", " | ")
            raise PacketGateError(f"DEADLINE_ICS_FAILED:rc={proc.returncode}:{detail}")
        return out.read_bytes()


def bundle_packet(files: list[Path], out_dir: Path, references: Path | None, *, repo_root: Path | None = None,
                  write_redacted_json: bool = False, labels: list[str] | None = None,
                  deadline_json: Path | None = None, radar_json: Path | None = None) -> dict[str, Any]:
    if not files:
        raise PacketGateError("NO_INPUT_FILES")
    root = (repo_root or Path(__file__).resolve().parent.parent).resolve()
    linter_path = root / "scripts" / "letter_linter.py"

    if out_dir.exists() or out_dir.is_symlink():
        raise PacketGateError(f"OUT_DIR_EXISTS:{out_dir}")
    for parent in out_dir.parents:
        if parent.exists() and parent.is_symlink():
            raise PacketGateError(f"SYMLINK_PARENT_REFUSED:out_dir:{parent}")

    if labels is not None and len(labels) != len(files):
        raise PacketGateError("LABEL_COUNT_MISMATCH")

    staged: dict[str, bytes] = {}
    redaction_audit: dict[str, list[str]] = {}
    has_md_letters = any(p.suffix.lower() in LETTER_SUFFIXES for p in files)
    has_any_text = any(p.suffix.lower() in TEXT_SUFFIXES for p in files)
    has_json = any(p.suffix.lower() in JSON_SUFFIXES for p in files)
    if has_md_letters and references is None:
        raise PacketGateError("REFERENCES_REQUIRED_FOR_LETTERS")
    redact_fn = load_redact_fn(root) if has_json else None

    for i, src in enumerate(files):
        assert_safe_regular_file(src, "input")
        name = labels[i] if labels else src.name
        if not SAFE_NAME_RE.match(name) or name in {".", ".."}:
            raise PacketGateError(f"UNSAFE_DEST_NAME:{name}")
        if name in staged:
            raise PacketGateError(f"DUPLICATE_FILENAME:{name}")
        suffix = src.suffix.lower()
        if suffix in TEXT_SUFFIXES and (suffix in LETTER_SUFFIXES or references is not None):
            if references is None:
                raise PacketGateError("REFERENCES_REQUIRED_FOR_LETTERS")
            run_letter_linter(linter_path, src, references)
            staged[name] = src.read_bytes()
        elif suffix in JSON_SUFFIXES:
            assert redact_fn is not None
            clean, blocked = check_json_payload(src, redact_fn, write_redacted_json)
            staged[name] = clean
            if blocked:
                redaction_audit[name] = blocked
        else:
            staged[name] = src.read_bytes()

    if redaction_audit:
        staged["REDACTION_AUDIT.json"] = (json.dumps(redaction_audit, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")

    if deadline_json is not None:
        staged["deadlines.ics"] = generate_deadline_ics_bytes(deadline_json, root)
    if radar_json is not None:
        assert_safe_regular_file(radar_json, "radar_json")
        staged["statute_radar.json"] = radar_json.read_bytes()

    os.makedirs(out_dir, mode=0o700, exist_ok=False)
    for name in sorted(staged.keys()):
        atomic_write_bytes(out_dir / name, staged[name], mode=0o600)

    manifest_lines = [f"{sha256_file(out_dir / name)}  {name}" for name in sorted(staged.keys(), key=lambda s: s.encode("utf-8"))]
    atomic_write_bytes(out_dir / "MANIFEST.sha256", ("\n".join(manifest_lines) + "\n").encode("utf-8"), mode=0o600)
    return {"out_dir": str(out_dir), "file_count": len(staged), "redacted_files": sorted(redaction_audit.keys())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Bundle reviewer packet after redaction/citation gates.")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--file", action="append", default=[], help="Source file to include (repeatable)")
    ap.add_argument("--label", action="append", default=[], help="Optional dest name for corresponding --file")
    ap.add_argument("files", nargs="*", help="Positional input files (alternative to --file)")
    ap.add_argument("--references", default=None, help="REFERENCES.csv (required if any .md/.txt included)")
    ap.add_argument("--write-redacted-json", action="store_true", help="Write redacted JSON + REDACTION_AUDIT.json instead of failing on PII")
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--deadline-json", default=None, help="Optional deadline JSON (pa_appeal_deadlines.py output) to export as deadlines.ics")
    ap.add_argument("--radar-json", default=None, help="Optional statute radar snapshot JSON to include as statute_radar.json")
    ap.add_argument("--attest", action="store_true", help="Write ATTESTATION.json with packet file hashes/root hash")
    args = ap.parse_args(argv)

    files = [Path(p) for p in (args.file or [])] + [Path(p) for p in (args.files or [])]
    labels = args.label if args.label else None
    try:
        result = bundle_packet(
            files=files,
            out_dir=Path(args.out_dir),
            references=Path(args.references) if args.references else None,
            repo_root=Path(args.repo_root) if args.repo_root else None,
            write_redacted_json=args.write_redacted_json,
            labels=labels,
            deadline_json=Path(args.deadline_json) if args.deadline_json else None,
            radar_json=Path(args.radar_json) if args.radar_json else None,
        )
    except PacketGateError as e:
        print(f"GATE_FAILED: {e}", file=sys.stderr)
        return 2
    if args.attest:
        out_dir = Path(result['out_dir'])
        files=[]
        for fp in sorted(x for x in out_dir.rglob('*') if x.is_file() and x.name != 'ATTESTATION.json'):
            h=hashlib.sha256()
            with fp.open('rb') as f:
                for c in iter(lambda:f.read(1024*1024), b''):
                    h.update(c)
            files.append({'path':str(fp.relative_to(out_dir)),'sha256':h.hexdigest(),'bytes':fp.stat().st_size})
        root_hash = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',',':')).encode()).hexdigest()
        att={'ok':True,'file_count':len(files),'root_sha256':root_hash,'files':files}
        atomic_write_text(out_dir/'ATTESTATION.json', json.dumps(att, indent=2, ensure_ascii=False) + "\n", mode=0o600)
        result['attestation_root_sha256']=root_hash
    # preserve old simple output too
    print(f"packet={result['out_dir']}")
    print(f"files={result['file_count']}")
    print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
