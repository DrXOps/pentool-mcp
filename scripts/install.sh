#!/usr/bin/env sh
# One-command installer for pentool-mcp (native Linux/macOS; --mode wsl/docker supported).
set -eu

HARNESS="claude-code"
MODE="native"
PROJECT_DIR=""
IMAGE=""
LOCAL=""
YES=0
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: install.sh [options]

Options:
  --yes, -y              Non-interactive mode
  --dry-run              Print the install plan without changing anything
  --harness NAME         Harness id (claude-code or auto; default claude-code)
  --mode MODE            Supply mode: native (default), wsl, docker
  --project-dir DIR      Project directory (alias: --dir)
  --dir DIR              Alias for --project-dir
  --image IMAGE          Docker image (docker mode)
  --local PATH           Install pentool-mcp from a local path/wheel instead of PyPI
  -h, --help             Show this help
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --yes|-y) YES=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --harness) HARNESS="${2:?--harness needs a value}"; shift 2 ;;
    --harness=*) HARNESS="${1#*=}"; shift ;;
    --mode) MODE="${2:?--mode needs a value}"; shift 2 ;;
    --mode=*) MODE="${1#*=}"; shift ;;
    --project-dir|--dir) PROJECT_DIR="${2:?--project-dir needs a value}"; shift 2 ;;
    --project-dir=*|--dir=*) PROJECT_DIR="${1#*=}"; shift ;;
    --image) IMAGE="${2:?--image needs a value}"; shift 2 ;;
    --image=*) IMAGE="${1#*=}"; shift ;;
    --local) LOCAL="${2:?--local needs a value}"; shift 2 ;;
    --local=*) LOCAL="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "install.sh: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$MODE" in
  native|wsl|docker) ;;
  *) echo "install.sh: unknown mode: $MODE (expected native, wsl or docker)" >&2; exit 2 ;;
esac

case "$HARNESS" in
  claude-code|auto) ;;
  *) echo "install.sh: unknown harness: $HARNESS (available: claude-code)" >&2; exit 2 ;;
esac

PYTHON_BIN=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  fi
done
if [ -z "$PYTHON_BIN" ]; then
  echo "install.sh: Python >= 3.10 is required" >&2
  exit 1
fi
PYTHON_VERSION="$("$PYTHON_BIN" --version 2>&1)"

INSTALL_CMD=""
if [ -n "$LOCAL" ]; then
  if command -v uv >/dev/null 2>&1; then
    INSTALL_CMD="uv tool install $LOCAL"
  elif command -v pipx >/dev/null 2>&1; then
    INSTALL_CMD="pipx install $LOCAL"
  elif "$PYTHON_BIN" -m pip --version >/dev/null 2>&1; then
    INSTALL_CMD="$PYTHON_BIN -m pip install --user $LOCAL"
  else
    echo "install.sh: no uv, pipx or pip found; install Python packaging tools first" >&2
    exit 1
  fi
else
  if command -v uv >/dev/null 2>&1; then
    INSTALL_CMD="uv tool install pentool-mcp"
  elif command -v pipx >/dev/null 2>&1; then
    INSTALL_CMD="pipx install pentool-mcp"
  elif "$PYTHON_BIN" -m pip --version >/dev/null 2>&1; then
    INSTALL_CMD="$PYTHON_BIN -m pip install --user pentool-mcp"
  else
    echo "install.sh: no uv, pipx or pip found; install one of them first" >&2
    exit 1
  fi
fi

TARGET_DIR="${PROJECT_DIR:-$PWD}"
if [ -f "$HOME/.pentool/license.dat" ]; then
  PRO_LINE="PRO: license detected (optional: pentool-mcp pro install)"
else
  PRO_LINE="PRO: skipped (no license)"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "install.sh plan (dry-run):"
  echo "  python: $PYTHON_VERSION ($PYTHON_BIN)"
  echo "  package: pentool-mcp (depends on pentool-core)"
  echo "  package install: $INSTALL_CMD"
  echo "  harness: $HARNESS"
  echo "  mode: $MODE"
  echo "  target: $TARGET_DIR"
  echo "  skills: pentool-mcp install --harness $HARNESS --mode $MODE --dir $TARGET_DIR"
  echo "  browser: optional (Lightpanda; plain HTTP fallback if unavailable)"
  echo "  $PRO_LINE"
  exit 0
fi

echo "install.sh: installing pentool-mcp ($INSTALL_CMD)"
if [ -n "$LOCAL" ]; then
  if command -v uv >/dev/null 2>&1; then uv tool install "$LOCAL";
  elif command -v pipx >/dev/null 2>&1; then pipx install "$LOCAL";
  else "$PYTHON_BIN" -m pip install --user "$LOCAL"; fi
else
  if command -v uv >/dev/null 2>&1; then uv tool install pentool-mcp;
  elif command -v pipx >/dev/null 2>&1; then pipx install pentool-mcp;
  else "$PYTHON_BIN" -m pip install --user pentool-mcp; fi
fi

run_mcp() {
  if command -v pentool-mcp >/dev/null 2>&1; then
    pentool-mcp "$@"
  else
    "$PYTHON_BIN" -m pentool_mcp "$@"
  fi
}

set -- install --harness "$HARNESS" --mode "$MODE" --yes
if [ -n "$PROJECT_DIR" ]; then set -- "$@" --dir "$PROJECT_DIR"; fi
if [ -n "$IMAGE" ]; then set -- "$@" --image "$IMAGE"; fi
run_mcp "$@"

run_mcp browser install || echo "install.sh: browser step skipped (optional)" >&2
if [ -f "$HOME/.pentool/license.dat" ]; then
  run_mcp pro install || true
else
  echo "PRO: skipped (no license)" >&2
fi
run_mcp doctor
echo "install.sh: done"
