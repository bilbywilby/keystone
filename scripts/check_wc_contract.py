#!/usr/bin/env python3
"""Minimal stdlib CI contract check for wc_api and wildcard snapshot."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_wc_api(raw_input: str, action: str = "to_cents") -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    return subprocess.run(
        [sys.executable, "-m", "wildcards.wc_api", "--action", action, "--input", "-"],
        input=raw_input,
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        env=env,
        check=False,
    )


def _assert_error_shape(proc: subprocess.CompletedProcess[str], case_name: str, *, action: str) -> None:
    if proc.returncode != 2:
        raise AssertionError(f"{case_name}: expected exit code 2, got {proc.returncode}; stderr={proc.stderr!r}; stdout={proc.stdout!r}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"{case_name}: stdout is not valid JSON ({exc}): {proc.stdout!r}") from exc
    if not isinstance(data, dict):
        raise AssertionError(f"{case_name}: response must be JSON object, got {type(data).__name__}")
    if data.get("ok") is not False:
        raise AssertionError(f"{case_name}: expected ok=false, got {data!r}")
    err = data.get("error")
    if not isinstance(err, dict):
        raise AssertionError(f"{case_name}: missing error object in {data!r}")
    if not isinstance(err.get("type"), str) or not err["type"]:
        raise AssertionError(f"{case_name}: missing error.type in {data!r}")
    if not isinstance(err.get("message"), str) or not err["message"]:
        raise AssertionError(f"{case_name}: missing error.message in {data!r}")
    if data.get("action") != action:
        raise AssertionError(f"{case_name}: expected action {action!r}, got {data.get('action')!r}")


def _verify_snapshot_metadata() -> None:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    code = (
        "import json;"
        "from wildcards.wildcard_contract_snapshot import build_contract_snapshot;"
        "print(json.dumps(build_contract_snapshot('.')))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"snapshot builder failed (rc={proc.returncode}): stderr={proc.stderr!r}")
    snap: Any = json.loads(proc.stdout)
    if not isinstance(snap, dict):
        raise AssertionError(f"snapshot output must be object, got {type(snap).__name__}")
    if snap.get("schema_version") != "1.1":
        raise AssertionError(f"expected schema_version '1.1', got {snap.get('schema_version')!r}")
    if not isinstance(snap.get("action_count"), int) or snap["action_count"] < 0:
        raise AssertionError(f"expected non-negative int action_count, got {snap.get('action_count')!r}")
    if not isinstance(snap.get("default_fixture_paths"), list) or not snap["default_fixture_paths"]:
        raise AssertionError(f"expected non-empty default_fixture_paths, got {snap.get('default_fixture_paths')!r}")
    if not isinstance(snap.get("actions"), list) or "wildcard_contract_snapshot" not in snap["actions"]:
        raise AssertionError("snapshot actions missing wildcard_contract_snapshot")


def main() -> int:
    malformed_cases = [
        ("malformed_json_brace", "{bad json"),
        ("malformed_json_truncated", '{"a": 1'),
    ]
    for name, payload in malformed_cases:
        _assert_error_shape(_run_wc_api(payload), name, action="to_cents")

    non_dict_cases = [
        ("non_dict_list", '["not", "an", "object"]'),
        ("non_dict_int", "42"),
        ("non_dict_str", '"hello"'),
        ("non_dict_null", "null"),
    ]
    for name, payload in non_dict_cases:
        _assert_error_shape(_run_wc_api(payload), name, action="to_cents")

    _verify_snapshot_metadata()
    print("wc_contract_check: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
