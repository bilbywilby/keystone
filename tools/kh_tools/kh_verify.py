#!/usr/bin/env python3
"""Check a commit the way CI sees it: committed manifest, then GitHub Actions.
Exit: 0 pass, 1 fail, 2 not finished / nothing to judge, 3 tool error. Stdlib only."""
import argparse, hashlib, json, os, posixpath, re, subprocess, sys, tempfile, time
from datetime import datetime, timezone

OK_SKIP = {"skipped", "neutral"}
LINE = re.compile(r"^([0-9a-fA-F]{64}) [ *](.+)$")


class ToolError(Exception):
    pass


def run(cmd, cwd, data=None, tries=1):
    for attempt in range(1, tries + 1):
        try:
            p = subprocess.run(cmd, cwd=cwd, input=data, capture_output=True, timeout=120)
            if p.returncode == 0:
                return p.stdout
            err = p.stderr.decode(errors="replace").strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            err = str(e)
        if attempt < tries:
            time.sleep(2 ** attempt)
    raise ToolError(f"{' '.join(cmd[:3])}: {err}")


def text(cmd, cwd, **kw):
    return run(cmd, cwd, **kw).decode(errors="replace").strip()


def check_manifest(root, ref="HEAD", name="MANIFEST.sha256"):
    """Compare manifest hashes with committed blobs, not the working tree."""
    tree = {}
    for rec in run(["git", "ls-tree", "-r", "-z", "--full-tree", ref], root).split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            tree[path.decode(errors="surrogateescape")] = (mode, kind, oid)
    if name not in tree:
        return {"status": "FAIL", "error": f"{name} is not committed at {ref}"}
    body = run(["git", "cat-file", "blob", tree[name][2]], root).decode(errors="surrogateescape")
    res = {"checked": 0, "mismatch": [], "not_committed": [], "bad_lines": [], "unchecked": []}
    want, base = [], posixpath.dirname(name)
    for n, line in enumerate(body.split("\n"), 1):
        line = line.rstrip("\r")
        if not line or line.startswith("#"):
            continue
        m = LINE.match(line)
        if not m:
            res["bad_lines"].append(n)
            continue
        path = posixpath.normpath(posixpath.join(base, m.group(2)))
        if path not in tree:
            res["not_committed"].append(path)
        elif tree[path][1] != "blob" or tree[path][0] == "120000":
            res["unchecked"].append(path)
        else:
            want.append((path, m.group(1).lower(), tree[path][2]))
    if want:
        out = run(["git", "cat-file", "--batch"], root, data="".join(w[2] + "\n" for w in want).encode())
        pos = 0
        for path, digest, _ in want:
            end = out.index(b"\n", pos)
            size = int(out[pos:end].split()[2])
            blob = out[end + 1:end + 1 + size]
            pos = end + size + 2
            res["checked"] += 1
            if hashlib.sha256(blob).hexdigest() != digest:
                lf = blob.replace(b"\r\n", b"\n")
                alt = {hashlib.sha256(x).hexdigest() for x in (lf, lf.replace(b"\n", b"\r\n"))}
                res["mismatch"].append(path + (" (line endings only)" if digest in alt else ""))
    bad = res["mismatch"] or res["not_committed"] or res["bad_lines"] or not res["checked"]
    res["status"] = "FAIL" if bad else "PASS"
    return res


def judge(runs, required=()):
    """Pure verdict over `gh run list --json` rows. No runs is never a pass."""
    latest = {}
    for r in sorted(runs, key=lambda r: r["databaseId"]):
        latest[(r["workflowName"], r.get("event", ""))] = r
    rows = list(latest.values())
    failed = [r for r in rows if r["status"] == "completed" and r["conclusion"] not in OK_SKIP | {"success"}]
    pending = [r for r in rows if r["status"] != "completed"]
    green = {r["workflowName"] for r in rows if r["status"] == "completed" and r["conclusion"] == "success"}
    missing = sorted(set(required) - green)
    if failed:
        status = "FAIL"
    elif pending:
        status = "PENDING"
    elif not green or missing:
        status = "INCOMPLETE"
    else:
        status = "PASS"
    return {"status": status, "failed": failed, "pending": pending, "missing_required": missing, "runs": rows}


def slug_of(url):
    m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
    if not m:
        raise ToolError(f"origin is not a GitHub remote: {url}")
    return m.group(1)


def check_ci(root, slug, sha, required=(), wait=0):
    cmd = ["gh", "run", "list", "--repo", slug, "--commit", sha, "--limit", "100",
           "--json", "databaseId,workflowName,event,status,conclusion,url"]
    deadline, pause = time.monotonic() + wait, 10
    while True:
        res = judge(json.loads(run(cmd, root, tries=3)), required)
        if res["status"] in ("PASS", "FAIL") or time.monotonic() + pause > deadline:
            return res
        print(f"  CI {res['status']}; checking again in {pause}s", file=sys.stderr)
        time.sleep(pause)
        pause = min(pause * 2, 60)


def save_state(root, state):
    """Atomic write inside .git, so a dead session can resume and the tree stays clean."""
    path = os.path.join(root, text(["git", "rev-parse", "--git-path", "kh_state.json"], root))
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", nargs="?", default="all", choices=["all", "manifest", "ci"])
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--manifest", default="MANIFEST.sha256")
    ap.add_argument("--require", action="append", default=[], help="workflow name that must succeed")
    ap.add_argument("--wait", type=int, default=0, help="seconds to keep polling CI")
    a = ap.parse_args(argv)
    try:
        root = text(["git", "rev-parse", "--show-toplevel"], ".")
        sha = text(["git", "rev-parse", "--verify", a.ref + "^{commit}"], root)
        slug = slug_of(text(["git", "remote", "get-url", "origin"], root))
        print(f"repo {slug}  commit {sha[:12]}")
        state = {"checked_at": datetime.now(timezone.utc).isoformat(), "repo": slug, "sha": sha}
        if a.what != "ci":
            state["manifest"] = m = check_manifest(root, sha, a.manifest)
            print(f"manifest {m['status']}  checked={m.get('checked', 0)}")
            for key in ("error", "mismatch", "not_committed", "bad_lines", "unchecked"):
                if m.get(key):
                    print(f"  {key}: {m[key] if key == 'error' else m[key][:10]}")
            save_state(root, state)
        if a.what != "manifest":
            state["ci"] = c = check_ci(root, slug, sha, a.require, a.wait)
            print(f"ci {c['status']}  runs={len(c['runs'])}")
            for r in c["runs"]:
                print(f"  {r['conclusion'] or r['status']:<12} {r['workflowName']}")
            for r in c["failed"]:
                print(f"  see: gh run view {r['databaseId']} --repo {slug} --log-failed")
            if c["missing_required"]:
                print(f"  required but not green: {c['missing_required']}")
        print(f"state saved: {save_state(root, state)}")
    except (ToolError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    seen = {state[k]["status"] for k in ("manifest", "ci") if k in state}
    return 1 if "FAIL" in seen else 0 if seen == {"PASS"} else 2


if __name__ == "__main__":
    sys.exit(main())
