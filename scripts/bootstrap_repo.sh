#!/usr/bin/env bash
# Render a project template into a new directory.
#
# Usage:
#   bootstrap_repo.sh --template <name> --name <project> [options]
#
# Options:
#   --template NAME   Template under templates/ (required)
#   --name NAME       New project name, [a-z0-9._-] (required)
#   --package NAME    Python package name (default: derived from --name)
#   --owner OWNER     GitHub owner for the push command (default: GH_OWNER or bilbywilby)
#   --dest-root DIR   Where the project is created (default: ~/projects)
#   --execute         Actually create the files (default is a dry run)
#   --push            With --execute, create the GitHub repo and push (needs gh auth)
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
TEMPLATES_DIR="${WORKSPACE_DIR}/templates"

TEMPLATE=""
NAME=""
OWNER="${GH_OWNER:-bilbywilby}"
PACKAGE=""
DEST_ROOT="${HOME}/projects"
EXECUTE=0
PUSH=0

usage() {
  cat <<'EOF'
Usage: bootstrap_repo.sh --template <name> --name <project> [options]

Options:
  --template NAME   Template under templates/ (required)
  --name NAME       New project name, [a-z0-9._-] (required)
  --package NAME    Python package name (default: derived from --name)
  --owner OWNER     GitHub owner for the push command (default: GH_OWNER or bilbywilby)
  --dest-root DIR   Where the project is created (default: ~/projects)
  --execute         Actually create the files (default is a dry run)
  --dry-run         Explicit dry run (the default)
  --push            With --execute, create the GitHub repo and push (needs gh auth)
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --template) TEMPLATE="${2:?--template needs a value}"; shift 2 ;;
    --name) NAME="${2:?--name needs a value}"; shift 2 ;;
    --package) PACKAGE="${2:?--package needs a value}"; shift 2 ;;
    --owner) OWNER="${2:?--owner needs a value}"; shift 2 ;;
    --dest-root) DEST_ROOT="${2:?--dest-root needs a value}"; shift 2 ;;
    --execute) EXECUTE=1; shift ;;
    --dry-run) EXECUTE=0; shift ;;
    --push) PUSH=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "${TEMPLATE}" ] || [ -z "${NAME}" ]; then
  usage >&2
  exit 2
fi

case "${NAME}" in
  .*|*[!a-z0-9._-]*) echo "invalid project name: ${NAME}" >&2; exit 2 ;;
esac
case "${OWNER}" in
  ""|*[!A-Za-z0-9-]*) echo "invalid owner: ${OWNER}" >&2; exit 2 ;;
esac

if [ -z "${PACKAGE}" ]; then
  PACKAGE="$(printf '%s' "${NAME}" | tr '.-' '__')"
fi
case "${PACKAGE}" in
  .*|*[!a-z0-9_]*) echo "invalid package name: ${PACKAGE}" >&2; exit 2 ;;
esac

TEMPLATE_DIR="${TEMPLATES_DIR}/${TEMPLATE}"
if [ ! -d "${TEMPLATE_DIR}" ]; then
  echo "unknown template: ${TEMPLATE}" >&2
  exit 2
fi

DEST="${DEST_ROOT}/${NAME}"
if [ -e "${DEST}" ]; then
  echo "destination already exists: ${DEST}" >&2
  exit 1
fi

render_text() {
  sed -e "s/{{PROJECT_NAME}}/${NAME}/g" \
      -e "s/{{PACKAGE}}/${PACKAGE}/g" \
      -e "s/{{OWNER}}/${OWNER}/g" \
      -e "s/{{YEAR}}/$(date +%Y)/g"
}

mapfile -t template_files < <(
  cd "${TEMPLATE_DIR}"
  find . -type f | LC_ALL=C sort
)

echo "template:    ${TEMPLATE_DIR}"
echo "project:     ${NAME}"
echo "package:     ${PACKAGE}"
echo "owner:       ${OWNER}"
echo "destination: ${DEST}"
echo
echo "files:"
for rel in "${template_files[@]}"; do
  rel="${rel#./}"
  printf '  %s\n' "$(printf '%s' "${rel}" | render_text)"
done

if [ "${EXECUTE}" -eq 0 ]; then
  echo
  echo "[DRY-RUN] would create the files above and run:"
  echo "  git -C \"${DEST}\" init -b main"
  echo "  (cd \"${DEST}\" && sha256sum -c MANIFEST.sha256)"
  if [ "${PUSH}" -eq 1 ]; then
    echo "  gh repo create \"${OWNER}/${NAME}\" --source \"${DEST}\" --private --push"
  fi
  exit 0
fi

mkdir -p "${DEST}"
chmod 0700 "${DEST}"

for rel in "${template_files[@]}"; do
  rel="${rel#./}"
  src="${TEMPLATE_DIR}/${rel}"
  rendered_rel="$(printf '%s' "${rel}" | render_text)"
  dst="${DEST}/${rendered_rel}"
  mkdir -p "$(dirname "${dst}")"
  chmod 0700 "$(dirname "${dst}")"
  tmp="$(mktemp "${dst}.tmp.XXXXXX")"
  render_text < "${src}" > "${tmp}"
  if [ -x "${src}" ]; then
    chmod 0700 "${tmp}"
  else
    chmod 0600 "${tmp}"
  fi
  mv -f "${tmp}" "${dst}"
done

(
  cd "${DEST}"
  find . -type f ! -name 'MANIFEST.sha256' -print0 |
    LC_ALL=C sort -z |
    xargs -0 sha256sum > MANIFEST.sha256
)
chmod 0600 "${DEST}/MANIFEST.sha256"
(
  cd "${DEST}"
  sha256sum -c MANIFEST.sha256 >/dev/null
)

git -C "${DEST}" init -q -b main
echo "created ${DEST}"

if [ "${PUSH}" -eq 1 ]; then
  gh repo create "${OWNER}/${NAME}" --source "${DEST}" --private --push
fi
