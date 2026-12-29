#!/usr/bin/env sh
set -eu
umask 077

# check_mirror_preflight MIRROR_PATH REQUIRE_WRITABLE(0|1)
# Rejects symlinked paths/ancestors; warns when not a mountpoint; optionally verifies writability.
check_mirror_preflight() {
  mirror_path="${1:-}"
  require_writable="${2:-0}"

  if [ -z "$mirror_path" ]; then
    return 0
  fi

  # Reject symlinked mirror path itself
  if [ -L "$mirror_path" ]; then
    echo "ERROR: mirror path is a symlink: $mirror_path" >&2
    return 2
  fi

  # Reject symlinked ancestors (walk down existing/new path components)
  _check_path="$mirror_path"
  case "$_check_path" in
    /*) : ;;
    *) _check_path="$(pwd)/$_check_path" ;;
  esac
  _accum=""
  # split on /
  _rest="${_check_path#/}"
  while [ -n "$_rest" ]; do
    case "$_rest" in
      */*) _part="${_rest%%/*}"; _rest="${_rest#*/}" ;;
      *) _part="$_rest"; _rest="" ;;
    esac
    [ -n "$_part" ] || continue
    _accum="${_accum}/${_part}"
    if [ -L "$_accum" ]; then
      echo "ERROR: mirror path has symlink ancestor: $_accum" >&2
      return 2
    fi
  done

  # Mountpoint check (warn only)
  _mounted=0
  if command -v mountpoint >/dev/null 2>&1; then
    if mountpoint -q -- "$mirror_path" >/dev/null 2>&1; then
      _mounted=1
    else
      echo "WARN: mirror path is not a mountpoint: $mirror_path" >&2
    fi
  else
    # Fallback to /proc/mounts when mountpoint command is unavailable.
    if [ -r /proc/mounts ]; then
      if awk -v p="$mirror_path" '$2==p{found=1} END{exit(found?0:1)}' /proc/mounts; then
        _mounted=1
      else
        echo "WARN: mirror path not found in /proc/mounts: $mirror_path" >&2
      fi
    else
      echo "WARN: cannot verify mountpoint (no mountpoint command, no /proc/mounts): $mirror_path" >&2
    fi
  fi

  if [ "$require_writable" = "1" ] || [ "$require_writable" = "true" ]; then
    mkdir -p -- "$mirror_path"
    # Re-check after creation
    if [ -L "$mirror_path" ]; then
      echo "ERROR: mirror path became a symlink: $mirror_path" >&2
      return 2
    fi
    _probe="$(mktemp "$mirror_path/.preflight_write.XXXXXX" 2>/dev/null || true)"
    if [ -z "$_probe" ]; then
      echo "ERROR: mirror path not writable: $mirror_path" >&2
      return 3
    fi
    rm -f -- "$_probe"
    # enforce mode (best-effort; do not fail if already correct)
    chmod 0700 -- "$mirror_path" 2>/dev/null || true
  else
    # dry-run: do not create directory
    :
  fi

  return 0
}
