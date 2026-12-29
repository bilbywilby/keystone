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
        "s1=build_contract_snapshot('.'); s2=build_contract_snapshot('.');"
        "print(json.dumps({'s1':s1,'s2':s2}, sort_keys=True))"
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
    payload: Any = json.loads(proc.stdout)
    snap = payload["s1"]
    snap2 = payload["s2"]
    if json.dumps(snap, sort_keys=True) != json.dumps(snap2, sort_keys=True):
        raise AssertionError("snapshot is non-deterministic across repeated builds")
    if not isinstance(snap, dict):
        raise AssertionError(f"snapshot output must be object, got {type(snap).__name__}")
    if snap.get("schema_version") != "1.1":
        raise AssertionError(f"expected schema_version '1.1', got {snap.get('schema_version')!r}")
    actions = snap.get("actions")
    action_count = snap.get("action_count")
    if not isinstance(actions, list) or "wildcard_contract_snapshot" not in actions:
        raise AssertionError("snapshot actions missing wildcard_contract_snapshot")
    if not isinstance(action_count, int) or action_count != len(actions):
        raise AssertionError(f"action_count mismatch: {action_count!r} != {len(actions) if isinstance(actions,list) else 'n/a'}")
    fixtures = snap.get("default_fixture_paths")
    if not isinstance(fixtures, list) or not fixtures:
        raise AssertionError(f"missing default_fixture_paths: {fixtures!r}")
    if any(not isinstance(x, str) or x.startswith('/') or x.startswith('\\') for x in fixtures):
        raise AssertionError(f"default_fixture_paths must be relative strings: {fixtures!r}")


def _run_wc_api_args(args: list[str], raw_input: str = "") -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    return subprocess.run(
        [sys.executable, "-m", "wildcards.wc_api", *args],
        input=raw_input,
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        env=env,
        check=False,
    )


def _verify_describe_contract() -> None:
    base = _run_wc_api_args(["--list-actions"])
    if base.returncode != 0:
        raise AssertionError(f"list-actions failed: {base.stderr!r}")
    d = json.loads(base.stdout)
    if sorted(d.keys()) != ["action_count", "actions", "ok"]:
        raise AssertionError(f"backward-compat keys changed: {sorted(d.keys())}")
    for lang in ("en", "es"):
        proc = _run_wc_api_args(["--list-actions", "--describe", "--lang", lang])
        if proc.returncode != 0:
            raise AssertionError(f"describe {lang} failed: {proc.stderr!r}")
        out = json.loads(proc.stdout)
        if out.get("schema_version") != "1.1" or out.get("lang") != lang:
            raise AssertionError(f"describe {lang} metadata mismatch")
        if set(out.get("actions", [])) != set((out.get("descriptions") or {}).keys()):
            raise AssertionError(f"describe {lang} key parity mismatch")
    bad = _run_wc_api_args(["--list-actions", "--describe", "--lang", "fr"])
    if bad.returncode != 2:
        raise AssertionError(f"invalid lang should exit 2, got {bad.returncode}")
    err = json.loads(bad.stdout)
    if err.get("ok") is not False or err.get("supported_langs") != ["en", "es"]:
        raise AssertionError(f"invalid lang error shape mismatch: {err!r}")


def main() -> int:
    malformed_cases = [
        ("malformed_json_brace", "{bad json"),
        ("malformed_json_truncated", '{"a": 1'),
        ("utf8_bom_invalid", "\ufeffnot-json"),
        ("trailing_tokens", '{"ok": true} trailing_garbage'),
    ]
    for name, payload in malformed_cases:
        _assert_error_shape(_run_wc_api(payload), name, action="to_cents")

    non_dict_cases = [
        ("non_dict_list", '["not", "an", "object"]'),
        ("non_dict_int", "42"),
        ("non_dict_str", '"hello"'),
        ("non_dict_null", "null"),
        ("non_dict_true", "true"),
        ("non_dict_false", "false"),
    ]
    for name, payload in non_dict_cases:
        _assert_error_shape(_run_wc_api(payload), name, action="to_cents")

    # Empty/whitespace stdin becomes empty payload object; action still errors cleanly.
    _assert_error_shape(_run_wc_api("   \n\t  "), "blank_stdin_empty_payload", action="to_cents")

    _verify_snapshot_metadata()
    _verify_describe_contract()
    print("wc_contract_check: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
