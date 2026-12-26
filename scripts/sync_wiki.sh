#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Validate/sync docs/wiki/ to GitHub wiki repo (safe by default).
# Use case: Maintainer publishes wiki after docs changes.
# Example: sh scripts/sync_wiki.sh --validate-only

DRY_RUN=0
VALIDATE_ONLY=0
ALLOW_CREATE_BRANCH=0
REPO_ROOT="${PWD}"
SRC_DIR="${REPO_ROOT}/docs/wiki"
WIKI_REMOTE="https://github.com/bilbywilby/keystone.wiki.git"
TARGET_BRANCH=""
COMMIT_MSG="sync: update wiki pages from docs/wiki"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --validate-only) VALIDATE_ONLY=1 ;;
    --allow-create-branch) ALLOW_CREATE_BRANCH=1 ;;
    --repo) shift; REPO_ROOT="$1"; SRC_DIR="${REPO_ROOT}/docs/wiki" ;;
    --remote) shift; WIKI_REMOTE="$1" ;;
    --branch) shift; TARGET_BRANCH="$1" ;;
    --commit-msg) shift; COMMIT_MSG="$1" ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
  esac
  shift
done

[ -d "$SRC_DIR" ] || { printf 'Missing source dir: %s\n' "$SRC_DIR" >&2; exit 1; }
[ -f "${SRC_DIR}/Home.md" ] || { printf 'Missing Home.md in %s\n' "$SRC_DIR" >&2; exit 1; }

normalize_branch() {
  raw="$1"
  case "$raw" in
    refs/heads/*) printf '%s\n' "${raw#refs/heads/}" ;;
    *) printf '%s\n' "$raw" ;;
  esac
}

validate_branch_name() {
  name="$1"
  [ -n "$name" ] || return 1
  git check-ref-format --branch "$name" >/dev/null 2>&1
}

detect_remote_head_branch() {
  remote="$1"
  symref="$(git ls-remote --symref "$remote" HEAD 2>/dev/null | awk '$1 == "ref:" && $3 == "HEAD" { print $2; exit }')"
  if [ -n "$symref" ]; then
    normalize_branch "$symref"
    return 0
  fi

  heads="$(git ls-remote --heads "$remote" 2>/dev/null | awk '{ print $2 }')"
  if [ -z "$heads" ]; then
    return 1
  fi

  case "$heads" in
    *refs/heads/master*) printf 'master\n'; return 0 ;;
    *refs/heads/main*) printf 'main\n'; return 0 ;;
  esac

  count="$(printf '%s\n' "$heads" | wc -l | tr -d ' ')"
  if [ "$count" -eq 1 ]; then
    normalize_branch "$heads"
    return 0
  fi
  return 2
}

BRANCH=""
REMOTE_IS_EMPTY=0
if [ -n "$TARGET_BRANCH" ]; then
  BRANCH="$(normalize_branch "$TARGET_BRANCH")"
  validate_branch_name "$BRANCH" || { printf 'Invalid branch name: %s\n' "$TARGET_BRANCH" >&2; exit 2; }
  if [ "$VALIDATE_ONLY" -eq 0 ]; then
    if ! git ls-remote --heads "$WIKI_REMOTE" "refs/heads/${BRANCH}" 2>/dev/null | grep -q .; then
      # Branch missing; see if remote is reachable/empty.
      if git ls-remote "$WIKI_REMOTE" >/dev/null 2>&1; then
        if [ -z "$(git ls-remote --heads "$WIKI_REMOTE" 2>/dev/null)" ]; then
          REMOTE_IS_EMPTY=1
        else
          REMOTE_IS_EMPTY=1
        fi
      else
        printf 'Unable to reach remote or verify branch %s on %s\n' "$BRANCH" "$WIKI_REMOTE" >&2
        exit 1
      fi
    fi
    if [ "$REMOTE_IS_EMPTY" -eq 1 ] && [ "$ALLOW_CREATE_BRANCH" -ne 1 ]; then
      printf 'Refusing to create missing branch %s without --allow-create-branch\n' "$BRANCH" >&2
      exit 1
    fi
  fi
elif [ "$VALIDATE_ONLY" -eq 1 ]; then
  BRANCH="(validate-only)"
else
  set +e
  DETECTED="$(detect_remote_head_branch "$WIKI_REMOTE")"
  DETECT_RC=$?
  set -e
  if [ "$DETECT_RC" -eq 0 ] && [ -n "$DETECTED" ]; then
    BRANCH="$(normalize_branch "$DETECTED")"
    validate_branch_name "$BRANCH" || { printf 'Invalid detected branch: %s\n' "$BRANCH" >&2; exit 1; }
    REMOTE_IS_EMPTY=0
  elif [ "$DETECT_RC" -eq 1 ] && [ "$ALLOW_CREATE_BRANCH" -eq 1 ]; then
    BRANCH="master"
    REMOTE_IS_EMPTY=1
  else
    printf 'Unable to safely determine target branch for %s (rc=%d); pass --branch explicitly\n' "$WIKI_REMOTE" "$DETECT_RC" >&2
    exit 1
  fi
fi

python3 - "$SRC_DIR" << 'PYEOF'
import os, re, sys

src = sys.argv[1]
md_files = sorted(f for f in os.listdir(src) if f.endswith(".md"))
if not md_files:
    raise SystemExit("No Markdown files found in docs/wiki")

heading_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
link_re = re.compile(r"\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
fence_re = re.compile(r"^(```|~~~)")

def slugify_heading(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_~]+", "", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text

def extract_anchors(content: str) -> set[str]:
    anchors = set()
    in_fence = False
    fence_marker = ""
    counts = {}
    for line in content.splitlines():
        fm = fence_re.match(line.lstrip())
        if fm:
            marker = fm.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_marker = marker
                continue
            elif fence_marker == marker:
                in_fence = False
                fence_marker = ""
                continue
        if in_fence:
            continue
        hm = heading_re.match(line)
        if hm:
            base = slugify_heading(hm.group(2))
            if base:
                idx = counts.get(base, 0)
                anchor = base if idx == 0 else f"{base}-{idx}"
                counts[base] = idx + 1
                anchors.add(anchor)
    return anchors

errors = []
slug_owners = {}
exact_files = set(md_files)
file_anchors = {}

for name in md_files:
    path = os.path.join(src, name)
    if os.path.islink(path):
        errors.append(f"{name}: symlink is not allowed")
        continue
    slug_key = name[:-3].lower()
    slug_owners.setdefault(slug_key, []).append(name)
    with open(path, "r", encoding="utf-8") as fh:
        data = fh.read()
    if not data.strip():
        errors.append(f"{name}: empty file")
        file_anchors[name] = set()
        continue
    file_anchors[name] = extract_anchors(data)

for slug_key, owners in sorted(slug_owners.items()):
    if len(owners) > 1:
        errors.append(f"case-insensitive slug collision for '{slug_key}': {', '.join(owners)}")

slug_to_file = {name[:-3].lower(): name for name in md_files}

for name in md_files:
    path = os.path.join(src, name)
    if os.path.islink(path):
        continue
    with open(path, "r", encoding="utf-8") as fh:
        data = fh.read()
    in_fence = False
    fence_marker = ""
    for line_no, line in enumerate(data.splitlines(), start=1):
        fm = fence_re.match(line.lstrip())
        if fm:
            marker = fm.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_marker = marker
                continue
            elif fence_marker == marker:
                in_fence = False
                fence_marker = ""
                continue
        if in_fence:
            continue
        for raw_target in link_re.findall(line):
            if raw_target.startswith(("http://", "https://", "mailto:")):
                continue
            if "#" in raw_target:
                target_part, anchor = raw_target.split("#", 1)
                anchor = anchor.strip().lower()
            else:
                target_part, anchor = raw_target, ""
            target_part = target_part.split("?", 1)[0]
            if target_part == "":
                if anchor and anchor not in file_anchors.get(name, set()):
                    errors.append(f"{name}:{line_no}: missing anchor '#{anchor}'")
                continue
            if "/" in target_part:
                errors.append(f"{name}:{line_no}: relative slash link '{raw_target}' may break flat wiki slugs")
                continue
            resolved_name = target_part if target_part in exact_files else slug_to_file.get(
                target_part[:-3].lower() if target_part.lower().endswith(".md") else target_part.lower()
            )
            if not resolved_name:
                errors.append(f"{name}:{line_no}: broken link target '{raw_target}'")
                continue
            if anchor and anchor not in file_anchors.get(resolved_name, set()):
                errors.append(f"{name}:{line_no}: missing anchor '#{anchor}' in '{resolved_name}'")

if errors:
    for err in errors:
        print(f"VALIDATION ERROR: {err}", file=sys.stderr)
    raise SystemExit(1)

print(f"Validated {len(md_files)} wiki Markdown files (slugs + anchors).")
PYEOF

printf 'target branch: %s\n' "$BRANCH"

if [ "$VALIDATE_ONLY" -eq 1 ]; then
  printf 'Validation-only mode: skipping clone/push.\n'
  exit 0
fi

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/keystone-wiki.XXXXXX")"
trap 'rm -rf "$WORK_DIR"' EXIT HUP INT TERM

if [ "$REMOTE_IS_EMPTY" -eq 1 ]; then
  git init -b "$BRANCH" "$WORK_DIR/wiki"
  git -C "$WORK_DIR/wiki" remote add origin "$WIKI_REMOTE"
else
  git clone --depth 1 --branch "$BRANCH" "$WIKI_REMOTE" "$WORK_DIR/wiki"
  CURRENT_BRANCH="$(git -C "$WORK_DIR/wiki" rev-parse --abbrev-ref HEAD)"
  if [ "$CURRENT_BRANCH" != "$BRANCH" ]; then
    printf 'Checked-out branch mismatch: expected %s, got %s\n' "$BRANCH" "$CURRENT_BRANCH" >&2
    exit 1
  fi
fi

find "$WORK_DIR/wiki" -maxdepth 1 -type f -name '*.md' -delete

for src_file in "$SRC_DIR"/*.md; do
  [ -f "$src_file" ] || continue
  base_name="$(basename "$src_file")"
  tmp_file="$(mktemp "${WORK_DIR}/wiki/.sync.XXXXXX")"
  cp -f "$src_file" "$tmp_file"
  chmod 0600 "$tmp_file"
  mv -f "$tmp_file" "${WORK_DIR}/wiki/${base_name}"
done

git -C "$WORK_DIR/wiki" add -A
git -C "$WORK_DIR/wiki" status --short

if [ "$DRY_RUN" -eq 1 ]; then
  git -C "$WORK_DIR/wiki" diff --cached --stat
  printf 'Dry-run complete (target branch: %s); no commit or push performed.\n' "$BRANCH"
  exit 0
fi

if git -C "$WORK_DIR/wiki" diff --cached --quiet; then
  printf 'No wiki changes to commit on branch %s.\n' "$BRANCH"
  exit 0
fi

git -C "$WORK_DIR/wiki" commit -m "$COMMIT_MSG"
git -C "$WORK_DIR/wiki" push -u origin "HEAD:refs/heads/${BRANCH}"
