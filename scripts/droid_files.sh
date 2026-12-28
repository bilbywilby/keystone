#!/usr/bin/env bash
# droid_files.sh - Termux <-> Android ("droid") file toolkit
#
# Zero-dependency helper for moving and auditing files between this Termux
# environment and the Android side of the phone (or the droid machine).
#
# Usage:
#   droid_files.sh inventory [dir]            File counts and sizes per directory
#   droid_files.sh hooks-audit [hooks_dir]    Find invalid bracket ranges in git hooks (HOOK-001)
#   droid_files.sh pull <remote_path> <dest>  Pull a file or folder from the phone (adb)
#   droid_files.sh run-as-pull <pkg> <remote_rel_path> <dest>
#                                            Pull from an app's private data (adb run-as)
#   droid_files.sh push <local_path> <remote_path>
#                                            Push a file to the phone (adb)
#   droid_files.sh transports                Show which transports are available
#
# All writes use umask 077 and atomic moves (temp file + mv).
set -euo pipefail
umask 077

SCRIPT_NAME=$(basename "$0")
DEFAULT_HOOKS_DIR="${DROID_HOOKS_DIR:-$HOME/.config/git-hooks}"

die() { printf '%s: %s\n' "$SCRIPT_NAME" "$*" >&2; exit 1; }
info() { printf '%s\n' "$*"; }

have() { command -v "$1" >/dev/null 2>&1; }

require_adb() {
    have adb || die "adb is not installed (Termux: pkg install android-tools; or connect ADB in AntiGem)"
    adb get-state >/dev/null 2>&1 || die "no adb device connected (check 'adb devices' and USB debugging / wireless debugging)"
}

# Pull through adb with a temp dir, then move into place atomically.
atomic_pull() {
    local remote_path=$1 dest=$2
    local tmp
    tmp=$(mktemp -d "${TMPDIR:-$PWD}/droid-pull.XXXXXX")
    adb pull "$remote_path" "$tmp/" >/dev/null
    mkdir -p "$dest"
    local pulled
    pulled=$(find "$tmp" -mindepth 1 -maxdepth 1 -print -quit)
    [ -n "$pulled" ] || die "nothing was pulled from $remote_path"
    mv -f "$pulled" "$dest"/
    rm -rf "$tmp"
    info "pulled $remote_path -> $dest/$(basename "$pulled")"
}

cmd_inventory() {
    local root=${1:-.}
    [ -d "$root" ] || die "not a directory: $root"
    find "$root" -type f 2>/dev/null | awk -F/ '{
        dir="";
        for (i = 1; i < NF; i++) dir = dir (i > 1 ? "/" : "") $i;
        n[dir]++; s[dir] += 1;
    } END {
        for (d in n) printf "%6d files  %s\n", n[d], d;
    }' | sort || true
    printf '%s\n' "--"
    printf '%s total files, %s\n' "$(find "$root" -type f 2>/dev/null | wc -l)" "$(du -sh "$root" 2>/dev/null | cut -f1)"
}

# HOOK-001: grep: Invalid range end is almost always a bad bracket expression
# in a hook script: reversed range ([Z-A]), locale-dependent mixed case
# ([a-Z]) or an unclosed bracket. POSIX classes ([:alpha:]) are fine.
cmd_hooks_audit() {
    local hooks_dir=${1:-$DEFAULT_HOOKS_DIR}
    [ -d "$hooks_dir" ] || die "hooks directory not found: $hooks_dir"
    info "Hooks directory: $hooks_dir"
    python3 - "$hooks_dir" <<'PY'
import os
import re
import stat
import sys

hooks_dir = sys.argv[1]
bracket_re = re.compile(r'\[(\^?)([^\]\n]+)\]')
range_re = re.compile(r'(.)-(.)')

def is_executable(path):
    try:
        st = os.stat(path)
    except OSError:
        return False
    return bool(st.st_mode & stat.S_IXUSR) and os.path.isfile(path)

files = [os.path.join(hooks_dir, n) for n in sorted(os.listdir(hooks_dir))
         if is_executable(os.path.join(hooks_dir, n))]

if not files:
    print("No executable hook files found.")
    sys.exit(1)

print(f"Scanning {len(files)} executable hook file(s)")
found = 0
for path in files:
    try:
        lines = open(path, "r", errors="replace").readlines()
    except OSError as exc:
        print(f"{path}: cannot read: {exc}")
        continue
    for lineno, raw in enumerate(lines, 1):
        line = raw.replace("[[", "  ").replace("]]", "  ")
        for m in bracket_re.finditer(line):
            body = m.group(2)
            if body.startswith(":") and body.endswith(":"):
                continue  # POSIX class
            for r in range_re.finditer(body):
                start, end = r.group(1), r.group(2)
                reason = None
                if ord(start) > ord(end):
                    reason = f"reversed range '{start}' > '{end}'"
                elif start.isalpha() and end.isalpha() and start.islower() != end.islower():
                    reason = "mixed-case range (locale-dependent)"
                if reason:
                    found += 1
                    print(f"{path}:{lineno}: {m.group(0)}  -> {reason}")
                    print(f"    {raw.rstrip()[:120]}")
print(f"Done: {found} suspicious bracket expression(s).")
sys.exit(0 if found == 0 else 3)
PY
}

cmd_pull() {
    [ $# -eq 2 ] || die "usage: $SCRIPT_NAME pull <remote_path> <dest>"
    require_adb
    atomic_pull "$1" "$2"
}

cmd_run_as_pull() {
    [ $# -eq 3 ] || die "usage: $SCRIPT_NAME run-as-pull <package> <remote_rel_path> <dest>"
    require_adb
    local pkg=$1 rel=$2 dest=$3
    adb shell run-as "$pkg" ls "$rel" >/dev/null 2>&1 || die "run-as $pkg: cannot access $rel (debuggable app required)"
    local tmp
    tmp=$(mktemp -d "${TMPDIR:-$PWD}/droid-runas.XXXXXX")
    adb exec-out run-as "$pkg" cat "$rel" > "$tmp/$(basename "$rel")"
    mkdir -p "$dest"
    mv -f "$tmp/$(basename "$rel")" "$dest/"
    rm -rf "$tmp"
    info "pulled $pkg:$rel -> $dest/$(basename "$rel")"
}

cmd_push() {
    [ $# -eq 2 ] || die "usage: $SCRIPT_NAME push <local_path> <remote_path>"
    require_adb
    [ -e "$1" ] || die "local path not found: $1"
    adb push "$1" "$2" >/dev/null
    info "pushed $1 -> $2"
}

cmd_transports() {
    for t in adb rish su android-su; do
        if have "$t"; then info "$t: available"; else info "$t: missing"; fi
    done
}

main() {
    local sub=${1:-}
    [ $# -gt 0 ] && shift || true
    case "$sub" in
        inventory) cmd_inventory "$@" ;;
        hooks-audit) cmd_hooks_audit "$@" ;;
        pull) cmd_pull "$@" ;;
        run-as-pull) cmd_run_as_pull "$@" ;;
        push) cmd_push "$@" ;;
        transports) cmd_transports ;;
        *)
            die "unknown subcommand '${sub}'. See the header of $SCRIPT_NAME for usage."
            ;;
    esac
}

main "$@"
