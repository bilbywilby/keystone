import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def verify_manifest(manifest_path: Path) -> list[str]:
    errors: list[str] = []
    if not manifest_path.exists():
        return [f"missing manifest: {manifest_path}"]
    if manifest_path.is_symlink():
        return [f"manifest is symlink: {manifest_path}"]
    mode = manifest_path.stat().st_mode & 0o777
    if mode != 0o600:
        errors.append(f"manifest mode {oct(mode)} != 0o600")

    lines = manifest_path.read_text(encoding="utf-8").splitlines()
    entries: list[str] = []
    for idx, line in enumerate(lines, start=1):
        if "  " not in line:
            errors.append(f"malformed line {idx}")
            continue
        digest, rel = line.split("  ", 1)
        entries.append(rel)
        target = (manifest_path.parent / rel).resolve()
        if not target.is_relative_to(manifest_path.parent.resolve()):
            errors.append(f"path escape: {rel}")
            continue
        if target.is_symlink() or not target.is_file():
            errors.append(f"missing or symlink target: {rel}")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != digest:
            errors.append(f"checksum mismatch: {rel}")

    if entries != sorted(entries):
        errors.append("manifest entries are not LC_ALL=C / byte-sorted")
    return errors


def run_suite(suite_dir: str) -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", suite_dir, "-p", "test_*.py"],
        cwd=str(ROOT),
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def verify_contract_snapshot() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    code = (
        "import json,sys;"
        "from wildcards.wc_api import dispatch;"
        "r=dispatch('wildcard_contract_snapshot',{'repo_root':'.'})['result'];"
        "assert r['schema_version']=='1.1';"
        "assert r['replay_ok'] is True;"
        "assert isinstance(r['actions'], list) and 'wildcard_contract_snapshot' in r['actions'];"
        "assert r['snapshot_sha256'];"
        "print('OK: wildcard contract snapshot verified')"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def run_stdlib_purity() -> None:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/check_wildcards_stdlib_purity.py")], cwd=str(ROOT), env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def verify_fixture_integrity() -> None:
    # Contract fixtures must exist, be regular non-symlinks, and 0600.
    from wildcards.wildcard_contract_snapshot import DEFAULT_FIXTURE_PATHS
    for rel in DEFAULT_FIXTURE_PATHS:
        p = ROOT / rel
        if p.is_symlink() or not p.is_file():
            raise SystemExit(f"fixture missing/symlink/non-regular: {rel}")
        mode = p.stat().st_mode & 0o777
        if mode != 0o600:
            raise SystemExit(f"fixture mode {oct(mode)} != 0o600: {rel}")


def run_contract_check() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    script = ROOT / "scripts/check_wc_contract.py"
    if not script.exists() or script.is_symlink() or not os.access(script, os.X_OK):
        raise SystemExit(f"missing/non-executable/symlink contract check: {script}")
    proc = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
    # Also validate list-actions CLI payload shape/count.
    listed = subprocess.run([sys.executable, "-m", "wildcards.wc_api", "--list-actions"], cwd=str(ROOT), env=env, text=True, capture_output=True, check=False)
    if listed.returncode != 0:
        raise SystemExit(listed.returncode)
    data = json.loads(listed.stdout)
    actions = data.get("actions")
    if not data.get("ok") or not isinstance(actions, list) or data.get("action_count") != len(set(actions)):
        raise SystemExit("wildcards --list-actions contract mismatch")


def run_mutation_smoke() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    script = ROOT / "scripts/wc_mutation_smoke.py"
    if not script.exists() or script.is_symlink():
        raise SystemExit(f"missing/symlink mutation smoke: {script}")
    proc = subprocess.run([sys.executable, str(script), "--seed", "1337", "--cases-per-action", "4"], cwd=str(ROOT), env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def validate_real_world_fixtures() -> None:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    script = ROOT / "scripts/validate_wildcard_fixtures.py"
    fixture = ROOT / "tests/fixtures/wildcards_real_world_examples.jsonl"
    if not script.exists() or not fixture.exists():
        raise SystemExit("missing real-world fixture validator or fixture")
    proc = subprocess.run([sys.executable, str(script), str(fixture)], cwd=str(ROOT), env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def main() -> None:
    run_suite("wildcards/tests")
    run_suite("tests")
    verify_fixture_integrity()
    root_manifest = ROOT / "MANIFEST.sha256"
    if root_manifest.exists():
        errs = verify_manifest(root_manifest)
        if errs:
            raise SystemExit("MANIFEST audit failed:\n" + "\n".join(errs))
        print("OK: MANIFEST.sha256 verified")
    else:
        print("SKIP: root MANIFEST.sha256 not present")
    verify_contract_snapshot()
    run_contract_check()
    run_stdlib_purity()
    run_mutation_smoke()
    validate_real_world_fixtures()


if __name__ == "__main__":
    main()
